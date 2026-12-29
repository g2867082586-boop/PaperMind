"""Resident Paddle process. Read only trusted local filenames from the parent."""
import sys,json,traceback,paddle,cv2
from pathlib import Path
import numpy as np
from loop.common import paths
from papermind import ocr
# Paddle's native Windows file API cannot open a non-ASCII checkout path.
# Engine starts this worker at the repository root, so use the ASCII suffix.
if sys.platform == 'win32' and ocr.ROOT == Path.cwd():
    ocr.DET = ocr.DET.relative_to(ocr.ROOT)
det=ocr.Detector();rec=ocr.Recognizer();heads={}
for line in sys.stdin:
    try:
        tag,path=json.loads(line)
        if tag not in heads:heads[tag]=paddle.load(str(paths(tag)[1]))
        rec.fc.set_state_dict(heads[tag])
        image=cv2.imdecode(np.fromfile(path,dtype=np.uint8),cv2.IMREAD_COLOR|cv2.IMREAD_IGNORE_ORIENTATION)
        if image is None:raise ValueError(f"Cannot read image: {path}")
        quads=det.predict(image)
        results=rec.predict([ocr.rectify(image,q) for q in quads])
        print('PM>'+json.dumps([dict(quad=q,text=t,score=s) for q,(t,s) in zip(quads,results)]),flush=True)
    except Exception:
        traceback.print_exc()
        print('PM>null',flush=True)
