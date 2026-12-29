"""Python 3.9+ standard library only. Reproduce the PaperMind 24-page audit."""
import csv
import json
import statistics as st
from pathlib import Path
from collections import Counter
here=Path(__file__).resolve().parent
data=json.loads((here/'核验数据.json').read_text(encoding='utf8'))
labels=['题目','说明','答题区']

def iou(a,b):
    w=max(0,min(a[2],b[2])-max(a[0],b[0]))
    h=max(0,min(a[3],b[3])-max(a[1],b[1]))
    return w*h/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-w*h)

def score(r,field='submitted',cut=.5):
    # Follow the deployed experiment. Each submitted region claims at most
    # one reference of its own class, in annotation order, with no reuse.
    boxes,gt=r[field],r['reference']
    free=set(range(len(gt)))
    for b in boxes:
        choices=[(iou(b,g),-j) for j,g in enumerate(gt) if j in free and b[4]==g[4]]
        if choices:
            overlap,idx=max(choices)
            if overlap>=cut:free.remove(-idx)
    by_class=[]
    for c in range(3):
        n=sum(g[4]==c for g in gt)
        m=sum(gt[j][4]==c for j in free)
        s=sum(b[4]==c for b in boxes)
        by_class.append([n,m,s,s-(n-m)])
    if field=='submitted' and cut==.5:assert len(free)==r['reported_misses']
    return by_class

def unchanged(r):
    def norm(b):return tuple(round(x,6) for x in b)
    return sum((Counter(map(norm,r['initial']))&Counter(map(norm,r['submitted']))).values())

def counts(rows,field='submitted',cut=.5):
    parts=[score(r,field,cut) for r in rows]
    by_class=[[sum(x) for x in zip(*v)] for v in zip(*parts)]
    return [[sum(x) for x in zip(*by_class)]]+by_class

def overlap_diagnostics(rows):
    # Any positive intersection with the same class, regardless of box size.
    # This is a diagnostic, never a substitute for one-to-one IoU matching.
    absent=Counter()
    partial=Counter()
    for row in rows:
        for g in row['reference']:
            c=int(g[4])
            best=max((iou(g,b) for b in row['submitted'] if b[4]==c),default=0)
            if best==0:absent[c]+=1
            elif best<.5:partial[c]+=1
    print(rows[0]['group'],'无同类交叠',sum(absent.values()),'按题目、说明、答题区分别为',
          [absent[c] for c in range(3)],'存在交叠但不足 0.5 的数量',[partial[c] for c in range(3)])

def rate(r):
    a=counts([r])[0]
    return a[1]/a[0]

def summary(rows,field='submitted',cut=.5):
    t=[r['ms'] for r in rows]
    if field=='submitted':
        print(f"{len(rows)} 页，中位数 {st.median(t)/1000:.3f} 秒，均值 {st.mean(t)/1000:.3f} 秒，合计 {sum(t)/1000:.3f} 秒")
    for lab,(n,m,s,u) in zip(['全部']+labels,counts(rows,field,cut)):
        print(f"{lab} 参考未匹配 {m}/{n} ({m/n:.2%})  提交未匹配 {u}/{s} ({u/s:.2%})  F1 {2*(n-m)/(n+s):.2%}")

manual,assist=[sorted([r for r in data if r['group']==g],key=lambda x:x['pair']) for g in ('纯手工','预标注')]
assert len(manual)==len(assist)==12 and len(set(q['page'] for q in data))==24
assert all(m['pair']==p['pair']==j for j,(m,p) in enumerate(zip(manual,assist),1))
assert all(not r['initial'] for r in manual) and all(r['initial'] for r in assist)
assert all(r['ms']>0 for r in data)
if __name__=='__main__':
    for arm in (manual,assist):
        print(arm[0]['group'])
        summary(arm)
        overlap_diagnostics(arm)
    print('预标注原始 D0')
    summary(assist,'initial')
    print('原样保留',sum(unchanged(r) for r in assist),'框')
    mt,at=(st.median(r['ms'] for r in g) for g in (manual,assist))
    print(f'单页中位耗时差 {(mt-at)/1000:.3f} 秒，降幅 {1-at/mt:.2%}')
    fn=[counts(arm)[0][1]/counts(arm)[0][0] for arm in (manual,assist)]
    print(f'总体漏标率差 {(fn[0]-fn[1])*100:.2f} 个百分点')
    item=next(r for r in manual if r['task']==226)
    print('任务 226 每个手工答题区覆盖的参考答题区中心数',
          [sum(b[0]<=(g[0]+g[2])/2<=b[2] and b[1]<=(g[1]+g[3])/2<=b[3]
               for g in item['reference'] if g[4]==2) for b in item['submitted'] if b[4]==2])
    for pairs in (list(zip(manual,assist)),list(zip(manual,assist))[1:]):
        print('配对数',len(pairs),'预标注较快',sum(p['ms']<m['ms'] for m,p in pairs),
              '预标注漏标率较低、持平、较高',sum(rate(p)<rate(m) for m,p in pairs),
              sum(rate(p)==rate(m) for m,p in pairs),sum(rate(p)>rate(m) for m,p in pairs))
        for rows in zip(*pairs):
            n,m,s,u=counts(rows)[0]
            print(rows[0]['group'],st.median(r['ms'] for r in rows)/1000,m,n,round(m/n,6))
    with (here/'逐页核验.csv').open('w',encoding='utf-8-sig',newline='') as f:
        out=csv.writer(f)
        out.writerow(['配对','条件','任务','样本','首次操作','秒','重标','预填框','原样保留','提交框','参考框','匹配','未匹配参考框','未匹配提交框','漏标率']+[t+s for t in labels for s in ['参考','未匹配参考','提交','未匹配提交']])
        for r in sorted(data,key=lambda x:(x['pair'],x['group'])):
            (n,m,s,u),*cs=counts([r])
            action={'draw':'画框','move':'移动','delete':'删框','resize':'调整大小','label':'改类'}[r['first']]
            out.writerow([r['pair'],r['group'],r['task'],r['page'],action,r['ms']/1000,int(r['repeat']),len(r['initial']),unchanged(r),s,n,n-m,m,u,format(m/n,'.2%')]+sum(cs,[]))
