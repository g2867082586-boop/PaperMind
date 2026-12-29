"""Install and run the public PaperMind F2 demo with Python 3.11."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from http.client import HTTPException
import urllib.request
import venv
import webbrowser
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOLS = ROOT / "public_tools"
ARCHIVE = "F2-weights.zip"
URL = f"https://github.com/g2867082586-boop/PaperMind/releases/download/v1.0.0/{ARCHIVE}"


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download_weights(archive):
    print(f"正在从 GitHub 下载模型权重…\n{URL}", flush=True)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(URL, timeout=120) as src, archive.open("wb") as dst:
                total = int(src.headers.get("Content-Length", 0))
                while block := src.read(1024 * 1024):
                    dst.write(block)
                    if dst.tell() % (10 * 1024 * 1024) == 0:
                        print(f"  已下载 {dst.tell() / 1e6:.0f} MB", flush=True)
                if total and dst.tell() != total:
                    raise OSError("权重包下载不完整")
            if sha256(archive) != "a1358c957ab1fe16d3208dae6780d2b03d73d1b3bde2fa429a69c4e3ffef2fd5":
                raise OSError("下载的权重包校验失败")
            return
        except (OSError, HTTPException) as exc:
            if attempt == 2:
                raise RuntimeError(
                    f"下载失败，可手动下载 {ARCHIVE} 放在 run_f2.py 旁边后重试。\n{exc}"
                ) from exc
            print("下载中断，正在重试…", flush=True)
            time.sleep(2 ** attempt)


def ensure_weights():
    manifest = json.loads((TOOLS / "weights.json").read_text(encoding="utf-8-sig"))
    missing = {}
    for name, expected in manifest.items():
        dest = ROOT / name
        if not dest.resolve().is_relative_to(ROOT):
            raise ValueError(f"权重目录超出项目范围 {name}")
        if not dest.exists():
            missing[name] = dest
        elif sha256(dest) != expected:
            raise ValueError(f"已有权重校验失败，请先备份并移走该文件，再重试\n{dest}")
    if not missing:
        return

    # Verify every requested entry in a temporary folder before installing any of them.
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        archive = ROOT / ARCHIVE
        if not archive.is_file():
            archive = Path(tmp) / ARCHIVE
            download_weights(archive)
        with zipfile.ZipFile(archive) as package:
            for name in missing:
                path = Path(tmp) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                with package.open(name) as src, path.open("xb") as dst:
                    shutil.copyfileobj(src, dst)
                if sha256(path) != manifest[name]:
                    raise ValueError(f"{ARCHIVE} 中的 {name} 校验失败，请重新下载。")
        for name, dest in missing.items():
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists() or dest.is_symlink():
                raise FileExistsError(dest)
            (Path(tmp) / name).rename(dest)


def interpreter(override, folder, requirements):
    if override:
        python = Path(override).expanduser().absolute()
        if not python.is_file():
            raise FileNotFoundError(f"找不到指定的 Python 解释器 {python}")
        return python

    env = ROOT / folder
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    spec = TOOLS / requirements
    stamp = env / ".papermind-installed"
    fingerprint = sha256(spec)
    if not python.is_file():
        print(f"创建独立环境 {env}", flush=True)
        venv.create(env, with_pip=True)
    elif stamp.is_file() and stamp.read_text(encoding="ascii") == fingerprint:
        return python
    print(f"安装 {requirements} 的依赖，首次运行可能需要较长时间。", flush=True)
    subprocess.run([python, "-m", "pip", "install", "-r", spec], cwd=ROOT, check=True)
    stamp.write_text(fingerprint, encoding="ascii")
    return python


def main():
    parser = argparse.ArgumentParser(description="PaperMind F2 本地版面检测与文字识别")
    parser.add_argument("images", nargs="*", type=Path, help="试卷图片，默认使用三张公开示例")
    parser.add_argument("--weights-only", action="store_true", help="仅准备并校验权重")
    parser.add_argument("--open", action="store_true", help="完成后打开本地 HTML 报告")
    parser.add_argument("--python", default=os.getenv("PAPERMIND_PYTHON"),
                        help="直接使用已装好依赖的检测 Python 解释器")
    parser.add_argument("--ocr-python", default=os.getenv("PAPERMIND_OCR_PYTHON"),
                        help="直接使用已装好依赖的 OCR Python 解释器")
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 11):
        parser.error("请使用 Python 3.11，例如 py -3.11 run_f2.py")
    images = [p.expanduser().absolute() for p in args.images] or [
        TOOLS / "samples" / f"{i:03}.jpg" for i in range(1, 4)
    ]
    if not args.weights_only:
        for path in images:
            if not path.is_file():
                parser.error(f"图片不存在 {path}")
    ensure_weights()
    print("F2 权重 SHA-256 校验通过。", flush=True)
    if args.weights_only:
        return
    python = interpreter(args.python, ".venv", "runtime.txt")
    ocr = interpreter(args.ocr_python, ".ocr", "ocr.txt")
    out = ROOT / "results" / datetime.now().strftime("F2-%Y%m%d-%H%M%S-%f")
    subprocess.run(
        [python, "-X", "utf8", "-m", "public_tools.f2", *images, "--out", out],
        cwd=ROOT, check=True, env=dict(os.environ, PAPERMIND_OCR_PYTHON=str(ocr)),
    )
    report = out / "index.html"
    if not report.is_file():
        raise FileNotFoundError(report)
    print(f"结果已保存至 {report}")
    if args.open:
        webbrowser.open(report.as_uri())


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.CalledProcessError,
            zipfile.BadZipFile) as err:
        sys.exit(f"PaperMind 运行失败\n{err}")
