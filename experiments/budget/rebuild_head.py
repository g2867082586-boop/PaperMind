"""Restore trained detector tensors from D0 and the matching delta file. Usage: python rebuild_head.py /path/to/PaperMind 137 R3 /new/out.pt"""
import hashlib,json,sys
from pathlib import Path
import numpy as np
import torch
from ultralytics import YOLO
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(project,seed,version):
    w=Path(__file__).resolve().parent/'weights'
    info=json.loads((w/'manifest.json').read_text(encoding='utf8'))
    if int(seed) not in info['seeds'] or version not in info['tags']:raise ValueError('Invalid seed/version')
    base=Path(project)/'artifacts/layout/weights/best.pt'
    delta=w/f'{seed}-{version}.npz'
    if sha(base)!=info['initial'] or sha(delta)!=info['files'][delta.name]:raise ValueError('Weight file mismatch')
    model=YOLO(base)
    params=model.model.float().eval().state_dict()
    with np.load(delta,allow_pickle=False) as changes:
        for key in changes.files:
            if key not in params or changes[key].shape!=tuple(params[key].shape):raise ValueError(key)
            params[key]=torch.from_numpy(changes[key])
    model.model.load_state_dict(params,strict=True)
    return model
if __name__=='__main__':
    project,seed,tag,output=sys.argv[1:]
    path=Path(output)
    if path.exists() or path.suffix!='.pt':raise ValueError('Choose an unused .pt path')
    model=load(project,seed,tag)
    model.save(path)
    before=model.model.float().state_dict()
    after=YOLO(path).model.float().state_dict()
    assert all(torch.equal(a,after[k]) for k,a in before.items())
    print('Tensors saved and verified.',path)
