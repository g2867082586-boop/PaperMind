"""Prepare cleaned YOLO weights and export the single-pass detector for the offline edition."""

from pathlib import Path

import onnx
import torch
from ultralytics import YOLO
from ultralytics.nn.modules import Detect

root = Path(__file__).resolve().parents[1]
out = root / "artifacts/classshare/build"
out.mkdir(parents=True, exist_ok=True)
torch.set_num_threads(3)
ck = torch.load(
    root / "artifacts/generalize/average/weights/best.pt",
    map_location="cpu",
    weights_only=False,
)
for attrs in (ck["train_args"], ck["model"].args):
    for k, v in list(attrs.items()):
        if "/Users/" in str(v):
            attrs[k] = (
                "dataset.yaml"
                if k == "data"
                else "yolo11s.pt"
                if k == "model"
                else None
            )
ck["model"].pt_path = "best.pt"
torch.save(ck, out / "best.pt")
net = YOLO(out / "best.pt").model.float().eval()
net.fuse(verbose=False)
for m in net.modules():
    if isinstance(m, Detect):
        m.export = True
        m.format = "onnx"
        m.dynamic = False
        m.xyxy = False
x = torch.zeros(1, 3, 1280, 1280)
with torch.no_grad():
    r = net(x)
    print(net.names, r.shape, flush=True)
    torch.onnx.export(
        net,
        x,
        out / "page.onnx",
        dynamo=False,
        opset_version=17,
        input_names=["image"],
        output_names=["boxes"],
    )
z = onnx.load(out / "page.onnx")
for n in z.graph.node:
    n.doc_string = ""
onnx.checker.check_model(z)
onnx.save(z, out / "page.onnx")
for name in ["page.onnx", "best.pt"]:
    d = (out / name).read_bytes()
    print(name, len(d), b"/Users/" in d)
