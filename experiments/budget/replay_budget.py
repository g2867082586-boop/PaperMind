"""Recalculate 18 test mAP50 values and paired differences, without network, annotations or third-party packages."""
from pathlib import Path
import bisect,hashlib,json,gzip,math,statistics
root=Path(__file__).resolve().parent
def read(p):return json.loads((root/p).read_text(encoding='utf8'))
def sha(p):return hashlib.sha256((root/p).read_bytes()).hexdigest()
def ap50(rows,c):
    pairs=sorted([pair for r in rows for pair in r['ap'][c]],key=lambda b:-b[0])
    n=sum(r['n'][c] for r in rows);p=[];r=[];tp=0
    for i,(_,hit) in enumerate(pairs,1):
        tp+=hit;p.append(tp/i);r.append(tp/n)
    for i in range(len(p)-2,-1,-1):p[i]=max(p[i],p[i+1])
    p.append(0.)
    return sum(p[bisect.bisect_left(r,i*.01)] for i in range(101))/101
def replay():
    seals=read('frozen.json');proto=read('protocol.json');results=read('summary.json')
    wm=read('weights/manifest.json')
    for f,h in wm['files'].items():assert sha('weights/'+f)==h
    assert sha('match_budget.py')==proto['script']
    held=None
    for j in '123':
        groups={};budgets=set()
        for a in 'RF':
            t=a+j
            scores=[]
            for s in proto['seeds']:
                base=Path('records')/str(s)/t;original=f'{s}/artifacts/loop/{t}'
                for f in ['dataset.json','fit.json','rec/sealed.json']:
                    assert sha(base/Path(f).name)==seals[original+'/'+f]
                assert sha(base.parent/'plan.json')==seals[f'{s}/artifacts/loop/plan.json']
                ds=read(base/'dataset.json')['pages']
                assert [r['page'] for r in ds]==proto['sets'][t]
                assert len(set(r['group'] for r in ds))==len(ds)
                budget=(len(ds),sum(sum(r['boxes'].values()) for r in ds),sum(r['lines'] for r in ds),read(base/'fit.json')['steps'])
                budgets.add(budget)
                with gzip.open(root/base/'test-pages.json.gz','rt',encoding='utf8') as f:rows=json.load(f)
                ids=[r['page'] for r in rows]
                if held is None:held=ids
                assert ids==held and len(set(ids))==120 and not set(ids).intersection(proto['sets'][t])
                scores.append(sum(ap50(rows,c) for c in range(3))/3)
                assert abs(scores[-1]-read(base/'test.json')['mAP50'])<1e-9
            assert abs(statistics.mean(scores)-results[t]['test'])<1e-9
            groups[a]=scores
        assert len(budgets)==1
        diff=[100*(b-a) for a,b in zip(groups['R'],groups['F'])]
        assert all(abs(x-y)<1e-8 for x,y in zip(diff,results['delta'+j]['values']))
        print('第'+j+'轮　共同预算（页、框、文字行、更新步数）',budget)
        print('随机组 %.2f%%　反馈组 %.2f%%　平均差 %+.2f 个百分点'%(100*statistics.mean(groups['R']),100*statistics.mean(groups['F']),statistics.mean(diff)))
        print('三组差值',' / '.join(f'{a:+.2f}' for a in diff))
    print('18 份逐页检测记录和模型增量文件核验通过。')
if __name__=='__main__':replay()
