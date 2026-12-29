'use strict';
(() => {
  const $ = selector => document.querySelector(selector);
  const all = selector => [...document.querySelectorAll(selector)];
  const labels = {
    question: ['题目', '#175cce'],
    instruction: ['说明', '#007a5a'],
    response_slot: ['答题区', '#c35200']
  };
  const canvas = $('#page'), ctx = canvas.getContext('2d');
  let sample, picture, predictions = [], mode = 'model', busy = false;
  const cut = () => Number($('#threshold').value) / 100;
  const filtered = () => predictions.filter(d => d.confidence >= cut());
  const status = text => { $('#status').textContent = text; };
  const percent = score => Math.round(score * 100) + '%';
  function paint() {
    if (!picture) return;
    const boxes = filtered();
    const shown = mode === 'truth' ? sample.truth : mode === 'model' ? boxes : [];
    $('#value').value = cut().toFixed(2);
    $('#count').textContent = boxes.length + ' 个框';
    $('#counts').replaceChildren();
    for (const [key, [name, color]] of Object.entries(labels)) {
      const row = document.createElement('div'), icon = document.createElement('i'), count = document.createElement('b');
      row.className = 'stat';
      icon.style.background = color;
      count.textContent = boxes.filter(d => d.kind === key).length;
      row.append(icon, name, count);
      $('#counts').append(row);
    }
    ctx.drawImage(picture, 0, 0);
    const scale = canvas.width / 1500;
    ctx.font = 'bold ' + 21*scale + 'px sans-serif';
    ctx.lineWidth = 4 * scale;
    for (const {kind, bbox:[x,y,r,b], confidence} of shown) {
      const [name,color] = labels[kind];
      ctx.strokeStyle = color;
      ctx.fillStyle = color + '10';
      ctx.fillRect(x,y,r-x,b-y);
      ctx.strokeRect(x,y,r-x,b-y);
      const label = name + (confidence === undefined ? '' : ' ' + percent(confidence));
      const width = ctx.measureText(label).width + 16*scale;
      const left = Math.min(x,canvas.width-width), top = Math.max(0,y-31*scale);
      ctx.fillStyle = color;
      ctx.fillRect(left,top,width,31*scale);
      ctx.fillStyle = '#fff';
      ctx.fillText(label,left+8*scale,top+23*scale);
    }
    $('#ocr').hidden = mode !== 'ocr';
    if (mode === 'ocr') {
      const list = $('#ocr ol');
      list.replaceChildren();
      for (const line of sample.lines) {
        const row = document.createElement('li'), score = document.createElement('small');
        score.textContent = percent(line.score);
        row.append(score, line.text);
        list.append(row);
        ctx.strokeStyle = '#8741b1';
        ctx.beginPath();
        for (const [x,y] of line.quad) ctx.lineTo(x,y);
        ctx.closePath();
        ctx.stroke();
      }
    }
    const caption = {
      model: '实时检测 · ' + boxes.length + ' 个框，阈值 ' + cut().toFixed(2),
      image: '原图 · ' + canvas.width + ' × ' + canvas.height,
      truth: '排版时生成的参考标注 · ' + (sample.truth || []).length + ' 个框',
      ocr: 'Python 预识别 · ' + (sample.lines || []).length + ' 行，文字见下方'
    };
    $('#caption').textContent = caption[mode] + '　·　点击试卷放大或缩小';
    for (const b of all('[data-mode]')) {
      b.classList.toggle('selected',b.dataset.mode === mode);
      b.hidden = !sample.truth && ['truth','ocr'].includes(b.dataset.mode);
    }
  }
  function lock(value) {
    busy = value;
    for (const b of all('button,input')) b.disabled = value;
  }
  async function recognize(item) {
    if (busy) return;
    lock(true);
    try {
      status('正在读取试卷…');
      const im = new Image();
      im.src = item.image;
      await im.decode();
      if (im.naturalWidth*im.naturalHeight > 40000000) throw Error('图片太大，请缩小至 4000 万像素以内。');
      picture = im;
      sample = item;
      predictions = [];
      mode = 'image';
      $('#title').textContent = item.title;
      for (const b of all('#samples button')) b.classList.toggle('selected', item.id === b.dataset.id);
      canvas.width = im.naturalWidth;
      canvas.height = im.naturalHeight;
      canvas.classList.remove('big');
      $('.viewer').scrollTop = 0;
      paint();
      status('正在本机运行 F2 检测器…');
      await new Promise(r => setTimeout(r,45));
      const start = performance.now();
      predictions = await window.detectPage(im);
      const seconds = ((performance.now() - start)/1000).toFixed(2);
      mode = 'model';
      paint();
      status('F2 检测完成 · ' + seconds + ' 秒');
    } catch (e) {
      status('识别失败，请检查图片、完整解压项目并使用新版 Edge 或 Chrome。' + e.message);
      console.error(e);
    } finally {
      lock(false);
    }
  }
  function download(blob, ext) {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'PaperMind-' + (sample.id || 'local') + '-' + ext;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  }
  $('#open').onclick = () => $('#file').click();
  $('#file').onchange = async e => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file) return;
    if (!['image/jpeg','image/png','image/webp'].includes(file.type)) {
      status('请使用 JPG、PNG 或 WebP 图片。');
      return;
    }
    const reader = new FileReader();
    reader.onload = () => recognize({title:file.name,image:reader.result});
    reader.onerror = () => status('未能读取图片。');
    reader.readAsDataURL(file);
  };
  $('#run').onclick = () => recognize(sample);
  $('#threshold').oninput = paint;
  canvas.onclick = () => canvas.classList.toggle('big');
  $('#png').onclick = () => canvas.toBlob(blob => download(blob,mode+'.png'));
  $('#json').onclick = () => {
    const result = {model:'F2', width:canvas.width, height:canvas.height, threshold:cut(), boxes:filtered()};
    download(new Blob([JSON.stringify(result,null,2)], {type:'application/json'}),'boxes.json');
  };
  for (const b of all('[data-mode]')) b.onclick = () => { mode = b.dataset.mode; paint(); };
  if (!window.examples || !window.pmNet || !window.pmWasm || !window.ort) {
    lock(true);
    status('缺少演示资源。请先完整解压下载的项目，保留 web 文件夹。');
    return;
  }
  for (const item of window.examples) {
    const b = document.createElement('button'), number = document.createElement('span');
    b.dataset.id = item.id;
    number.textContent = item.id.slice(-2);
    b.append(number, item.title);
    b.onclick = () => recognize(item);
    $('#samples').append(b);
  }
  recognize(window.examples[0]);
})();
