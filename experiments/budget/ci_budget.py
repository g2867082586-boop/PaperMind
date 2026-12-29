"""Reproduce the three paired bootstrap intervals using the archived predictions and NumPy."""
from pathlib import Path
import gzip,json
import numpy as np
from summarise_match import ap_by_page, read, SEEDS
root=Path(__file__).resolve().parent
def replay():
    summary=read(root/'summary.json')
    # The same page multiplicities are used for all trained models. The first row keeps all original pages once.
    w=np.vstack([np.ones((1,120),int),np.random.default_rng(421).multinomial(120,[1/120]*120,2000)])
    ids=None
    for j in '123':
        paired=[]
        for seed in SEEDS:
            scores=[]
            for arm in 'RF':
                path=root/'records'/str(seed)/(arm+j)
                with gzip.open(path/'test-pages.json.gz','rt',encoding='utf-8') as f:
                    rows=json.load(f)
                pages=[r['page'] for r in rows]
                if ids is None:ids=pages
                assert pages==ids and len(set(pages))==120
                values=ap_by_page(rows,w)
                assert abs(values[0]-read(path/'test.json')['mAP50'])<1e-9
                scores.append(values)
            paired.append((scores[1]-scores[0])*100)
        diff=np.mean(paired,axis=0)
        ci=np.percentile(diff[1:],[2.5,97.5])
        exp=summary['delta'+j]
        assert np.allclose(ci,exp['ci'],rtol=0,atol=1e-8)
        assert abs(diff[0]-exp['mean'])<1e-8
        print('第%s轮　平均差 %+.2f 个百分点，95%% 区间 %.2f 至 %.2f'%(j,diff[0],ci[0],ci[1]),flush=True)
if __name__=='__main__':replay()
