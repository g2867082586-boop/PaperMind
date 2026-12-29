"""Paired sensitivity experiment. No sampling on validation or test results.
Run after loop.restore: python3 match_budget.py /path/to/PaperMind /new/workspace
The output uses local symlinks to data, environments, and weights. Do not distribute this workspace.
"""
from pathlib import Path
from collections import Counter
import hashlib, json, sys, subprocess, shutil
def read(p):return json.loads(p.read_text(encoding='utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,x):
    p.parent.mkdir(exist_ok=True,parents=True)
    out=json.dumps(x,sort_keys=True,ensure_ascii=False,indent=1)
    if p.exists():
        if p.read_text()!=out:raise ValueError('Changed protocol: '+str(p))
    else:p.write_text(out,encoding='utf8')
SEEDS=[137,239,347]
TAGS=[s+str(i) for i in range(1,4) for s in 'RF']
def totals(r):return sum(r['boxes'].values()),r['lines']
def frontier(rows):
    """For each reachable removal budget keep the exclusion of latest ranks first.
    The score is removed rank sum, ties broken by the integer bitmask.
    """
    states=[{(0,0):(0,0)}]+[{} for _ in range(10)]
    for i,r in enumerate(rows):
        x,y=totals(r)
        for m in range(min(i+1,10),0,-1):
            cur=states[m]
            for (a,b),(v,mask) in states[m-1].items():
                k=(a+x,b+y);cand=(v+i+1,mask|(1<<i))
                if cand>cur.get(k,(-1,0)):cur[k]=cand
    X,Y=map(sum,zip(*(totals(r) for r in rows)))
    return {(X-x,Y-y):v for (x,y),v in states[10].items()}
def build(src):
    o=src/'artifacts/loop';plan=read(o/'plan.json')
    assert sha(src/'configs/math-v1.json')==plan['split']
    meta={r['key']:r for r in read(src/'configs/math-v1.json')['pages']}
    data={k:read(o/k/'dataset.json')['pages'] for k in ['D0',*TAGS]}
    out={'D0':data['D0']};audit=[]
    for j in range(1,4):
        names=['R'+str(j),'F'+str(j)]
        rows=[data[n][-40:] for n in names]
        assert all([p['page'] for p in data[n]]==plan['sets'][n] for n in names)
        A,B=map(frontier,rows)
        common=A.keys() & B.keys()
        # Prespecified tie-breakers: remove larger total rank, then smaller rank imbalance, then larger totals.
        key=max(common,key=lambda k:(A[k][0]+B[k][0],-abs(A[k][0]-B[k][0]),k))
        record=dict(round=j,boxes=key[0],lines=key[1],feasible_totals=len(common),kept={})
        for n,front,rs in zip(names,[A,B],rows):
            chosen=[r for i,r in enumerate(rs) if not (front[key][1]>>i)&1]
            parent='D0' if j==1 else n[0]+str(j-1)
            out[n]=out[parent]+chosen
            assert len(chosen)==30 and tuple(map(sum,zip(*(totals(r) for r in chosen))))==key
            assert len({meta[r['page']]['group'] for r in out[n]})==len(out[n])
            assert all(meta[r['page']]['split']=='full' for r in out[n])
            record['kept'][n]=[r['page'] for r in chosen]
        audit.append(record)
        print('Matched round',j,'new boxes and lines',key,'possible totals',len(common),flush=True)
    return out,dict(original=sha(o/'plan.json'),script=sha(Path(__file__)),seeds=SEEDS,rounds=audit,
      sets={k:[r['page'] for r in v] for k,v in out.items()},train=plan['train'],split=plan['split'],
      protocol='Fixed subsets of the original 40-page blocks. Keep 30 whole pages on each side, match exact box and OCR line totals, minimize sum of retained ranks. Three paired detector shuffle seeds, one deterministic OCR fit per arm/round. No model selection. Evaluate 18 detector snapshots only after sealing all versions.')
def link(src,dst):
    if dst.is_symlink() and dst.resolve()==src.resolve():return
    assert src.exists(),src
    dst.parent.mkdir(exist_ok=True,parents=True)
    dst.symlink_to(src,target_is_directory=src.is_dir())
def prepare(src,dest,sets,proto,seed):
    orig=src/'artifacts/loop';o=dest/'artifacts/loop'
    for path in ['papermind','scripts','loop']:
        p=orig/'source' if path=='loop' else src/path
        (dest/path).mkdir(exist_ok=True,parents=True)
        for file in p.glob('*.py'):
            target=dest/path/file.name
            if not target.exists():shutil.copy2(file,target)
            assert sha(target)==sha(file)
    for path in ['.venv','.ocr','configs','vendor','models','data','artifacts/layout','artifacts/recognition','artifacts/comparison','artifacts/loop/revisions']:
        link(src/path,dest/path)
    cfg=dict(proto,train=dict(proto['train'],seed=seed))
    put(o/'plan.json',cfg)
    for n in TAGS:
        v=o/n
        for row in sets[n]:
            k=row['page']
            link(orig/'revisions'/k/'labels.txt',v/'labels'/(k+'.txt'))
            assert sha(v/'labels'/(k+'.txt'))==row['det']
        put(v/'dataset.json',dict(name=n,pages=sets[n],selection=sha(o/'plan.json'),parent='D0' if n[1]=='1' else n[0]+str(int(n[1])-1)))
def run(src,root):
    sets,proto=build(src)
    put(root/'protocol.json',proto)
    locs=[root/str(i) for i in SEEDS]
    for seed,d in zip(SEEDS,locs):prepare(src,d,sets,proto,seed)
    def call(d,env,module,tags):
        subprocess.run([d/env/'bin/python','-u','-m','loop.'+module,*tags],cwd=d,check=True)
    for i,d in enumerate(locs):
        if not all((d/'artifacts/loop'/t/'fit.json').exists() for t in TAGS):call(d,'.venv','fit',TAGS)
        if not i:call(d,'.ocr','ctc',TAGS)
        else:
            for n in TAGS:link(locs[0]/'artifacts/loop'/n/'rec',d/'artifacts/loop'/n/'rec')
    def fingerprint():
        return {str(f.relative_to(root)):sha(f) for d in locs for f in [d/'artifacts/loop/plan.json',*(d/'loop').glob('*.py'),*(d/'artifacts/loop'/t/n for t in TAGS for n in ('detector.pt','dataset.json','fit.json','rec/best.pdparams','rec/sealed.json'))]}
    put(root/'frozen.json',fingerprint())
    for split in ('val','test'):
        for i,d in enumerate(locs):
            assert read(root/'frozen.json')==fingerprint()
            if i:
                for n in TAGS:link(locs[0]/'artifacts/loop'/n/(split+'-ocr.json'),d/'artifacts/loop'/n/(split+'-ocr.json'))
            py='from loop.score import detect,ocr; '+('' if i else f'ocr("{split}",{TAGS}); ')+f'detect("{split}",{TAGS})'
            subprocess.run([d/'.venv/bin/python','-u','-c',py],cwd=d,check=True)
    assert read(root/'frozen.json')==fingerprint()
    print('All trials finished')
if __name__=='__main__':run(*[Path(p).resolve() for p in sys.argv[1:]])
