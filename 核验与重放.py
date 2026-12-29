"""在新解压的工程内检查文件、数据隔离、训练版本及评估结果。只用标准库。"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from collections import Counter

root = Path(__file__).resolve().parent
art = root / "artifacts/loop"

def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def check(ok, label):
    if not ok:
        raise SystemExit("核验未通过　" + label)

def verify():
    manifest = (root / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    for line in manifest:
        expected, name = line.split("  ", 1)
        check((root/name).is_file() and sha(root/name)==expected, name)
    print(f"清单中的 {len(manifest)} 个文件均通过 SHA-256 核验。")
    config = root / "configs/math-v1.json"
    plan = load(art / "plan.json")
    check(sha(config)==plan["split"], "划分版本")
    used = [r for r in load(config)["pages"] if r["split"] in ("full","val","test")]
    check(Counter(r["split"] for r in used)=={"full":336,"val":80,"test":120}, "划分规模")
    for key in ("key","group","sha256"):
        check(len({r[key] for r in used})==536, "重复的 " + key)
    train = {r["key"] for r in used if r["split"]=="full"}
    sets = plan["sets"]
    cold = set(sets["D0"])
    check(len(cold)==30 and set(plan["pool"])==train-cold, "初始集和候选池")
    check(len(sets)==7, "版本数量")
    print("536 页的图像摘要、页号和分组均无重复。训练侧 336 页，验证 80 页，测试 120 页。")
    for tag in ["D0","R1","F1","R2","F2","R3","F3"]:
        ids = sets[tag]
        path = art/tag/"dataset.json"
        meta = load(path)
        check([p["page"] for p in meta["pages"]]==ids, tag+" 训练清单")
        check(len(set(ids))==len(ids) and set(ids)<=train, tag+" 划分隔离")
        check(all(sha(art/"revisions"/p["page"]/"labels.txt")==p["det"] for p in meta["pages"]), tag+" 区域标签")
        if tag=="D0":
            continue
        parent = "D0" if tag[1]=="1" else tag[0]+str(int(tag[1])-1)
        check(ids[:-40]==sets[parent] and meta["parent"]==parent, tag+" 新增页数或父版")
        check(meta["selection"]==sha(art/"plan.json"), tag+" 选样配置")
        fit = load(art/tag/"fit.json")
        ocr = load(art/tag/"rec/sealed.json")
        check(fit["dataset"]==ocr["dataset"]==sha(path), tag+" 数据集版本")
        check(fit["config"]==plan["train"] and fit["code"]==sha(art/"source/fit.py")
              and ocr["code"]==sha(art/"source/ctc.py"), tag+" 训练配置与代码")
    check(len(set(sets["R3"]) | set(sets["F3"]))==220, "训练页并集")
    ident = load(art/"rebuild.json")["identity"]
    check(ident["data"]==sha(art/"R1/dataset.json") and ident["config"]==plan["train"], "R1 复训记录")
    for name, digest in ident["code"].items():
        path = art/"source"/Path(name).name if name.startswith("loop/") else root/name
        check(sha(path)==digest, "R1 冻结代码 "+name)
    print("两组每轮各增加 40 页，合计 220 张不同训练页。R1 的数据、配置、冻结代码与重训记录一致。")
    print("逐页检测记录重算结果依次为版本、页数、题目 AP50、说明 AP50、答题区 AP50、mAP50。",flush=True)
    subprocess.run([sys.executable, str(root/"loop/replay.py")], cwd=root, check=True)

if __name__ == "__main__":
    verify()
