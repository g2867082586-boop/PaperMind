"""Produce a reproducible summary with paired whole-page bootstrap intervals for the three-seed mean."""
from pathlib import Path
import os,sys,json,hashlib,csv,shutil,gzip
import numpy as np
from match_budget import read,put,sha,TAGS,SEEDS,totals
def ap_by_page(rows,weights):
    # Score paths keep per-page prediction order, including ties in confidence.
    page_scores=np.zeros(len(weights))
    for cls in range(3):
        triples=np.asarray([(conf,hit,i) for i,r in enumerate(rows) for conf,hit in r['ap'][cls]],float)
        sort=np.argsort(-triples[:,0],kind='stable')
        hit=triples[sort,1];ids=triples[sort,2].astype(int)
        totals=weights@np.asarray([r['n'][cls] for r in rows])
        q=np.linspace(0,1,101)
        for i,(w,n) in enumerate(zip(weights,totals)):
            mult=w[ids]
            tp=(mult*hit).cumsum()
            pr=tp/np.maximum(1,mult.cumsum())
            pr=np.maximum.accumulate(pr[::-1])[::-1]
            page_scores[i]+=np.r_[pr,0][np.searchsorted(tp/n,q)].mean()/3
    return page_scores
def main(src,root,output):
    output.mkdir(exist_ok=True,parents=True)
    protocol=read(root/'protocol.json');frozen=read(root/'frozen.json')
    assert protocol['original']==sha(src/'artifacts/loop/plan.json')
    for rel,fp in frozen.items():assert sha(root/rel)==fp,rel
    for n in ['protocol.json','frozen.json']:shutil.copy2(root/n,output/n)
    test=[r['key'] for r in read(src/'configs/math-v1.json')['pages'] if r['split']=='test']
    w=np.vstack([np.ones((1,120),int),np.random.default_rng(421).multinomial(120,[1/120]*120,2000)])
    records=[];traces={};stats={}
    for s in SEEDS:
        o=root/str(s)/'artifacts/loop'
        for tag in TAGS:
            p=o/tag
            ds=read(p/'dataset.json');fit=read(p/'fit.json');ocr=read(p/'rec/sealed.json')
            assert [r['page'] for r in ds['pages']]==protocol['sets'][tag]
            assert fit['dataset']==sha(p/'dataset.json')
            assert fit['weights']==sha(p/'detector.pt') and ocr['weights']==sha(p/'rec/best.pdparams')
            v=read(p/'val.json');t=read(p/'test.json');rows=read(p/'test-pages.json')
            assert [r['page'] for r in rows]==test
            trace=ap_by_page(rows,w)
            assert abs(trace[0]-t['mAP50'])<1e-9,(tag,trace[0],t)
            traces[s,tag]=trace
            y,l=map(sum,zip(*(totals(r) for r in ds['pages'])))
            r=dict(base_seed=s,round_seed=s+int(tag[1]),version=tag,pages=len(ds['pages']),boxes=y,lines=l,slot_labels=sum(a['boxes'].get('答题区',0) for a in ds['pages']),steps=fit['steps'],val=v['mAP50'],test=t['mAP50'],question=t['ap'][0],instruction=t['ap'][1],slot=t['ap'][2],correct=t['text_correct'],total=t['text_total'],dataset=fit['dataset'],detector=fit['weights'],ocr=ocr['weights'])
            records.append(r)
            folder=output/'records'/str(s)/tag
            folder.mkdir(exist_ok=True,parents=True)
            for f in ['dataset.json','fit.json','rec/sealed.json','test.json','val.json']:shutil.copyfile(p/f,folder/Path(f).name)
            with gzip.open(folder/'test-pages.json.gz','wt',encoding='utf-8',compresslevel=4) as f:json.dump(rows,f,separators=(',',':'))
            shutil.copyfile(o/'plan.json',folder.parent/'plan.json')
            print(s,tag,round(r['test'],5),y,l,flush=True)
    for j in ['1','2','3']:
        R,F='R'+j,'F'+j
        a=[r for r in records if r['version'] in (R,F)]
        for k in ['boxes','pages','lines','steps']:assert len({r[k] for r in a})==1
        for label in [R,F]:
            stats[label]={k:float(np.mean([v[k] for v in a if v['version']==label])) for k in ['test','val','pages','boxes','lines','slot_labels','steps','question','instruction','slot','correct','total']}
        paired=np.array([traces[s,F]-traces[s,R] for s in SEEDS])*100
        stats['delta'+j]=dict(mean=paired[:,0].mean(),values=paired[:,0].tolist(),ci=np.percentile(paired.mean(axis=0)[1:],[2.5,97.5]).tolist())
    with (output/'三轮配对复训.csv').open('w',encoding='utf-8-sig') as f:
        c=csv.DictWriter(f,fieldnames=list(records[0]));c.writeheader();c.writerows(records)
    put(output/'summary.json',stats)
    print(json.dumps(stats,ensure_ascii=False,indent=1))
if __name__=='__main__':main(*[Path(t).resolve() for t in sys.argv[1:]])
