"""Run local F2 inference on one or more pages and write a browser report."""

import argparse
import hashlib
from html import escape
import json
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WEIGHTS = (
    "artifacts/loop/F2/detector.pt",
    "artifacts/loop/F2/rec/best.pdparams",
    "models/PP-OCRv5_mobile_rec_pretrained.pdparams",
    "models/PP-OCRv5_mobile_det_infer/inference.json",
    "models/PP-OCRv5_mobile_det_infer/inference.pdiparams",
)
LABELS = ("题目", "说明", "作答区")
COLORS = ("#135fc4", "#087760", "#a94600")


def verify_weights():
    manifest = json.loads((ROOT / "public_tools/weights.json").read_text(encoding="utf-8-sig"))
    for key in WEIGHTS:
        if key not in manifest:
            raise ValueError(f"权重校验清单缺少 {key}")
        if not (ROOT / key).is_file():
            raise FileNotFoundError(f"缺少权重 {key}，请先下载模型。")
        with (ROOT / key).open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != manifest[key]:
            raise ValueError(f"权重 SHA-256 校验失败，请重新下载 {key}")


def configure():
    for name, value in {
        "YOLO_OFFLINE": "true",
        "YOLO_AUTOINSTALL": "false",
        "NO_ALBUMENTATIONS_UPDATE": "1",
        "YOLO_CONFIG_DIR": str(ROOT / ".cache/ultralytics"),
        "MPLCONFIGDIR": str(ROOT / ".cache/matplotlib"),
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
    }.items():
        os.environ.setdefault(name, value)


HEADER = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>PaperMind · F2 识别结果</title>
<style>
body{font:16px/1.7 system-ui,sans-serif;color:#1d3041;background:#f2f5f6;margin:0 auto;padding:4vw;max-width:1280px}
h1,h2{line-height:1.3;overflow-wrap:anywhere}h2{font-size:1.2rem;margin:0}
article{margin:24px 0;background:white;border-radius:14px;padding:2vw}
small{color:#516674}b{margin-right:1em}label{cursor:pointer}
section{display:grid;grid-template-columns:3fr 2fr;gap:2em;margin-top:1em}
figure{margin:0;position:relative;align-self:start}img{display:block;width:100%}
svg{position:absolute;inset:0;width:100%;height:100%}rect,polygon{vector-effect:non-scaling-stroke;stroke-width:2}
rect{fill-opacity:.05}polygon{fill:#843ada;fill-opacity:.08;stroke:#843ada}
ol{padding-left:2em;margin:0;max-height:85vh;overflow:auto}li{overflow-wrap:anywhere;padding:.25em;border-bottom:1px solid #eee}
li::marker{color:#607485}li small{float:right;padding-left:1em}
#boxes:not(:checked)~article rect,#lines:not(:checked)~article polygon{display:none}
@media(max-width:800px){section{display:block}ol{max-height:none;margin-top:1em}}
</style>
<h1>PaperMind · F2 识别结果</h1>
<p>勾选图层查看预测区域。右侧文字按 OCR 检测顺序排列，百分比为模型置信度。</p>
<input type="checkbox" id="boxes" checked><label for="boxes">版面框</label>
"""


def page_html(src, name, result):
    boxes, lines = result["boxes"], result["lines"]
    marks, rows = [], []
    for x, y, right, bottom, score, kind in boxes:
        label, color = LABELS[int(kind)], COLORS[int(kind)]
        marks.append(
            f'<rect x="{x}" y="{y}" width="{right-x}" height="{bottom-y}" '
            f'fill="{color}" stroke="{color}"><title>{label} {score:.1%}</title></rect>'
        )
    for line in lines:
        text, score = escape(line["text"]), line["score"]
        points = " ".join(f"{x},{y}" for x, y in line["quad"])
        marks.append(f'<polygon points="{points}"><title>{text} {score:.1%}</title></polygon>')
        rows.append(f'<li><small>{score:.1%}</small>{text}</li>')
    return f"""
    <article><h2>{escape(src.name)}</h2>
    <small>{len(boxes)} 个版面框 · {len(lines)} 行文字 · 推理用时 {result['total_ms']/1000:.2f} 秒</small>
    <section><figure><img src="{name}" alt="试卷原图">
    <svg viewBox="0 0 {result['width']} {result['height']}">{''.join(marks)}</svg>
    </figure><ol>{''.join(rows)}</ol></section></article>
    """


def run(images, output):
    verify_weights()
    configure()
    from PIL import Image, ImageOps
    from loop.engine import Engine

    output.mkdir(parents=True, exist_ok=False)
    html = [HEADER]
    for label, color in zip(LABELS, COLORS):
        html.append(f'<b style="color:{color}">■ {label}</b>')
    html.append('<input type="checkbox" id="lines"><label for="lines" style="color:#843ada">OCR 文字框</label>')
    results = []
    engine = Engine()
    try:
        for n, src in enumerate(images, 1):
            print(f"[{n}/{len(images)}] {src.name}", flush=True)
            # Store the exact upright RGB pixels used by both models and the report.
            name = f"page-{n:03d}.png"
            with Image.open(src) as img:
                ImageOps.exif_transpose(img).convert("RGB").save(output / name)
            result = engine.parse("F2", output / name)
            results.append(result)
            html.append(page_html(src, name, result))
            print(f"  {len(result['boxes'])} 个版面框，{len(result['lines'])} 行文字", flush=True)
    finally:
        engine.close()
    (output / "results.json").write_text(
        json.dumps(results, ensure_ascii=False, allow_nan=False, indent=2), encoding="utf-8"
    )
    (output / "index.html").write_text("\n".join(html) + "</html>", encoding="utf-8")
    print((output / "index.html").resolve().as_uri())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", nargs="+", type=Path, help="输入试卷图片，按顺序处理")
    parser.add_argument("--out", type=Path, required=True, help="新建的输出目录")
    args = parser.parse_args()
    if args.out.exists():
        parser.error(f"输出目录已存在，请使用新目录 {args.out}")
    for src in args.images:
        if not src.is_file():
            parser.error(f"找不到输入图片 {src}")
    try:
        run(args.images, args.out)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
