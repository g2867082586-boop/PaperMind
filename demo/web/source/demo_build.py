from base64 import b64encode
from pathlib import Path

base = Path(__file__).resolve().parent
tmp = base.parent / "artifacts/classshare"
tool = tmp / "tooling/package/dist"
build = tmp / "build"


def encode(path):
    return b64encode(path.read_bytes()).decode("ascii")


s = (
    (base / "demo.html")
    .read_text()
    .replace(
        "/*__ORT__*/",
        (tool / "ort.wasm.min.js").read_text().split("//# sourceMappingURL=")[0],
    )
)
s = (
    s.replace("__SAMPLE__", encode(build / "sample.png"))
    .replace("__WASM__", encode(tool / "ort-wasm-simd.wasm"))
    .replace("__NET__", encode(build / "page.onnx"))
)
(build / "PaperMind.html").write_text(s)
