'use strict';
// Snapshot local predictions only. The audit queue has no network client.
const titleMap={primary:'融合模型 advance',raw:'YOLO 回放',live:'YOLO 实时',free:'独立模型 V7'};
let db,volatile=false,queueMap=new Map();
function useQueue(){
 return new Promise(resolve=>{
  try{
   const request=indexedDB.open('papermind-class-v1',1);
   request.onupgradeneeded=()=>request.result.createObjectStore('tasks',{keyPath:'key'});
   request.onsuccess=()=>{
    db=request.result;
    const read=db.transaction('tasks').objectStore('tasks').getAll();
    read.onsuccess=()=>{for(const x of read.result)queueMap.set(x.key,x);refreshCount();resolve()};
    read.onerror=()=>{volatile=true;resolve()};
   };
   request.onerror=()=>{volatile=true;resolve()};
  }catch{volatile=true;resolve()}
 });
}
const ready=useQueue();
const jobs=()=>[...queueMap.values()].filter(x=>x.state==='pending').sort((a,b)=>b.count-a.count||b.time.localeCompare(a.time));
function refreshCount(){$('pending').textContent=jobs().length}
async function writeTask(x){
 queueMap.set(x.key,x);refreshCount();
 if(volatile)return;
 try{await new Promise((yes,no)=>{
 const tx=db.transaction('tasks','readwrite');tx.oncomplete=yes;tx.onabort=no;tx.onerror=no;
 tx.objectStore('tasks').put(x)
 })}catch{volatile=true}
}
async function digestBytes(bytes){
 const hash=await crypto.subtle.digest('SHA-256',bytes);
 return [...new Uint8Array(hash)].map(x=>x.toString(16).padStart(2,'0')).join('')
}
function readData(file){
 return new Promise((ok,fail)=>{const r=new FileReader();r.onload=()=>ok(r.result);r.onerror=fail;r.readAsDataURL(file)})
}
function identity(){return (rec.custom?'本机图片':(split==='test'?'测试卷 ':'训练卷 ')+rec.id)+' / '+titleMap[mode]}
async function submit(kind,comment){
 const r=rec,t=mode,cut=t==='live'?Number($('cutoff').value)/100:t==='free'?null:[.3,.425,.6];
 const snapshot={model:titleMap[t],mode:t,slide:r.id,title:r.title,split:r.custom?'local':r.split,
 usage:r.split==='test'?'audit_only':'review_only',width:im.naturalWidth,height:im.naturalHeight,format:'xyxy-pixel',cut,
 boxes:t==='live'?live.filter(b=>b.confidence>=cut):r[t].boxes};
 const image=r.custom?await readData(r.file):im.src;
 const sha=r.sha||await digestBytes(await r.file.arrayBuffer());
 await ready;
 const key=await digestBytes(new TextEncoder().encode(JSON.stringify([sha,snapshot,kind])));
 const last=queueMap.get(key), count=(last?.count||0)+1;
 const task={key,sha,kind,comment:comment||last?.comment||'',time:new Date().toISOString(),count,state:kind==='正确'?'correct':'pending',snapshot,image};
 await writeTask(task);
 $('notice').textContent=(kind==='正确'?'已记为正确':count>1?'已合并同类上报，共 '+count+' 次':'已生成复核任务')+(volatile?'，仅本次有效，请导出':'，已保存到本机');
}
function failure(){$('notice').textContent='无法保存，请使用新版 Chrome 或 Edge 打开完整目录。'}
$('correct').onclick=async()=>{try{await submit('正确','')}catch{failure()}};
$('flag').onclick=()=>{$('who').textContent=identity();$('reportForm').reset();$('report').showModal()};
$('reportForm').onsubmit=async e=>{
 e.preventDefault();$('submitTask').disabled=true;
 try{await submit($('typ').value,$('fix').value.trim())}catch{failure()}
 finally{$('submitTask').disabled=false;$('report').close()}
};
function showQueue(){
 const rows=jobs();
 $('queueInfo').textContent='待复核 '+rows.length+' 条，已复核 '+[...queueMap.values()].filter(x=>x.state==='done').length+' 条。'+(volatile?'仅保留到关闭页面，请导出。':'数据只保存在当前浏览器。');
 $('entries').replaceChildren();$('archive').disabled=!rows.length;
 for(const x of rows){
  const n=document.createElement('div');n.className='row';
  n.innerHTML='<img alt=""><div><b></b><small></small><span></span></div><button>完成复核</button>';
  n.querySelector('img').src=x.image;
  n.querySelector('b').textContent=(x.snapshot.slide==='local'?x.snapshot.title:'试卷 '+x.snapshot.slide)+'　'+x.kind+' × '+x.count;
  n.querySelector('small').textContent=x.snapshot.model+' / '+x.snapshot.boxes.length+' 个预测框 / '+(x.snapshot.split==='test'?'测试页只读审计':'待人工确认');
  n.querySelector('span').textContent=x.comment;
  n.querySelector('button').onclick=async()=>{await writeTask({...x,state:'done'});showQueue()};
  $('entries').append(n);
 }
}
$('queue').onclick=async()=>{await ready;showQueue();$('jobs').showModal()};
$('archive').onclick=()=>{
 const link=document.createElement('a');link.href=URL.createObjectURL(new Blob([JSON.stringify({schema:'papermind.classroom.review.v1',tasks:jobs()})],{type:'application/json'}));
 link.download='PaperMind-review.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),3000);
};
for(const b of document.querySelectorAll('[data-close]'))b.onclick=()=>b.closest('dialog').close();
document.addEventListener('keydown',e=>{
 if(busy||loading||rec.custom||document.querySelector('dialog[open]')||e.ctrlKey||e.altKey||e.metaKey||['INPUT','SELECT','TEXTAREA'].includes(e.target.tagName))return;
 if(/^[1234]$/.test(e.key))$('views').children[Number(e.key)-1].click()
});
// Recompute from per-page confidence/hit logs, before display cutoffs.
function scoreRows(rows){
 const totals=[],scores=[];
 for(let c=0;c<3;c++){
  const n=rows.reduce((s,r)=>s+r.n[c],0);
  const pairs=rows.flatMap(r=>r.ap[c]).sort((a,b)=>b[0]-a[0]);
  let count=0;const precision=[],recall=[];
  for(const [,hit] of pairs){count+=hit;precision.push(count/(precision.length+1));recall.push(count/n)}
  for(let i=precision.length-2;i>=0;i--)precision[i]=Math.max(precision[i+1],precision[i]);
  let j=0,sum=0;
  for(let k=0;k<=100;k++){while(j<recall.length&&recall[j]<k*.01)j++;sum+=precision[j]||0}
  scores.push(sum/101);totals.push(n)
 }
 scores.push(scores.reduce((a,b)=>a+b)/3);totals.push(totals.reduce((a,b)=>a+b));
 return {totals,scores}
}
function recalc(){
 const y=scoreRows(pmEvidence.raw),p=scoreRows(pmEvidence.primary),fmt=v=>(100*v).toFixed(2)+'%';
 $('metrics').replaceChildren();
 [...names,'mAP50'].forEach((name,i)=>{
 const row=$('metrics').insertRow();
 for(const t of [name,p.totals[i],fmt(y.scores[i]),fmt(p.scores[i])])row.insertCell().textContent=t
 });
 $('basis').textContent='融合后提高 '+((p.scores[3]-y.scores[3])*100).toFixed(2)+' 个百分点。匹配条件为同类、一对一、IoU ≥ 0.5。统计覆盖全部 120 页，网页仅展示其中 11 页测试样本。';
}
$('eval').onclick=()=>{recalc();$('results').showModal()};
$('redo').onclick=()=>{recalc();$('redo').textContent='已重新计算';setTimeout(()=>$('redo').textContent='重新计算',1200)};

const slideTitles=["数学试卷识别的数据闭环与选样实验", "一道题的边界错误会影响整页切题", "试卷识别与反馈回流架构", "YOLO 题目合并错误的反馈与复核", "漏检复核与预标注效率对照", "从一条标注追溯到模型版本", "同样新增 120 页，反馈组领先 1.93 个百分点", "两组的检测差距约有 88% 来自答题区", "标注量相同时，两组检测成绩接近", "同一份反馈用于复训，只有一版通过发布校验", "V1 的题目边界由 YOLO 决定", "从几何规则到整题核验", "最终版能从文字行补出整题框", "三折训练让模型见到更多错框", "新增 882 页试卷，迁移收益有限", "融合让测试 mAP50 提高了 4.77 个百分点"];
// Offline slide show. Keep model state and the current presentation position in one tab.
let slideNumber=1;
function go(n){
 slideNumber=Math.min(slideTitles.length,Math.max(n,1));
 $('projection').src='web/slides/s-'+slideNumber+'.png';
 $('projection').alt=slideTitles[slideNumber-1];$('folio').textContent=slideNumber+' / '+slideTitles.length;
 $('backSlide').disabled=slideNumber===1;
 $('forwardSlide').disabled=slideNumber===slideTitles.length;
 $('toDemo').textContent=slideNumber===4?'演示试卷 402':'现场演示';
 $('toDemo').classList.toggle('green',slideNumber===4);
}
function project(){
 if($('deck').open)return;
 $('deck').showModal();go(slideNumber);$('toDemo').focus({preventScroll:true})
}
function hideShow(){
 $('deck').close();
 $('play').textContent='继续放映';
}
async function demo(){
 const sample=slideNumber===4;
 if(sample)slideNumber=5;
 hideShow();
 if(sample&&!busy){
 mode='raw';view='model';checks.forEach(c=>c.checked=true);$('labels').checked=false;
 await choose('test',pages.test.findIndex(r=>r.id==='402'));
 if(mode!=='raw') {mode='raw';view='model';info();render()}
 $('method').focus({preventScroll:true});$('method').blur()
 }
}
$('play').onclick=project;
$('deck').oncancel=e=>{e.preventDefault();hideShow()};
$('toDemo').onclick=demo;
$('expand').onclick=async()=>{
 try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}
 catch{$('expand').textContent='请用浏览器全屏'}
};
document.addEventListener('fullscreenchange',()=>{$('expand').textContent=document.fullscreenElement?'退出全屏':'全屏'});
$('startover').onclick=()=>go(1);$('projection').onclick=$('forwardSlide').onclick=()=>go(slideNumber+1);$('backSlide').onclick=()=>go(slideNumber-1);
document.addEventListener('keydown',e=>{
 if(e.metaKey||e.ctrlKey||e.altKey)return;
 const key=e.key;
 if(!$('deck').open){
  if(key.toLowerCase()==='p'&&!document.querySelector('dialog[open]')&&!['INPUT','TEXTAREA','SELECT'].includes(e.target.tagName))project();
  return
 }
 if(['ArrowRight','PageDown',' '].includes(key)){go(slideNumber+1)}
 else if(['ArrowLeft','PageUp'].includes(key))go(slideNumber-1);
 else if(/^[1-9]$/.test(key))go(Number(key));
 else if(key==='Home')go(1);
 else if(key==='End')go(slideTitles.length);
 else if(key.toLowerCase()==='d')demo();
 else if(key.toLowerCase()==='p')hideShow();
 else return;
 e.preventDefault();e.stopImmediatePropagation();
},true);
if(location.hash==='#show')project();
