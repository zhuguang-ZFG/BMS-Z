'use strict';
// Each terminal is identified by its part name and pin number. Merge wires before stamping.
function solveDC({parts, wires}, dt=0, previous=null, drive=1) {
  const parent = new Map();
  function root(k) {
    while (parent.has(k)) k = parent.get(k);
    return k;
  }
  function join(a,b) {
    if (root(a) !== root(b)) parent.set(root(a),root(b));
  }
  const pins = [];
  for (const {id,type} of parts) {
    pins.push(id+'.0');
    if (type === 'G') join(id+'.0','0');
    else pins.push(id+'.1');
  }
  if (!parts.some(p=>p.type==='G')) throw Error('请添加接地，并连接到回路参考点。');
  for (const [a,b] of wires) join(a,b);
  const nodes = [...new Set(pins.map(root))].filter(k=>k!==root('0'));
  const index = k=>nodes.indexOf(root(k));
  const n = nodes.length + parts.filter(p=>p.type==='V'||p.type==='L').length;
  const conducting=new Set();
  for(let iteration=0;iteration<24;iteration++) {
    const result=linearStep();
    let changed=false;
    for(const {id,type,value} of parts) {
      if(type!=='D') continue;
      const on=result.volts[id+'.0']-result.volts[id+'.1']>value;
      if(on===conducting.has(id)) continue;
      if(on) conducting.add(id); else conducting.delete(id);
      changed=true;
    }
    if(!changed) return result;
  }
  throw Error('二极管状态未收敛，请检查接线或缩短仿真时长。');

  function linearStep() {
    const m = Array.from({length:n},()=>new Float64Array(n+1));
    function add(i,j,v) { if(i>=0 && j>=0) m[i][j]+=v; }
    // Backward Euler. A capacitor stores voltage, an inductor stores current.
    const currents={};
    let branch = nodes.length;
    for (const {id,type,value} of parts) {
      const a=index(id+'.0'), b=index(id+'.1');
      if(type==='R'||type==='C'||type==='D') {
        let g=0, offset=0;
        if(type==='R') g=1/value;
        if(type==='C' && dt) {
          g=value*1e-6/dt;
          if(previous) offset=-g*(previous.volts[id+'.0']-previous.volts[id+'.1']);
        }
        if(type==='D') {
          g=1e-10;
          if(conducting.has(id)) { g+=1; offset=-value; }
        }
        currents[id]={g,offset};
        add(a,a,g); add(b,b,g); add(a,b,-g); add(b,a,-g);
        add(a,n,-offset); add(b,n,offset);
      } else if(type==='V'||type==='L') {
        if(a===b && type==='V') throw Error(id+' 两端短接，请检查导线。');
        add(a,branch,1); add(b,branch,-1); add(branch,a,1); add(branch,b,-1);
        if(type==='V') m[branch][n]=value*drive;
        else if(dt) {
          const z=value*1e-3/dt;
          m[branch][branch]=-z;
          m[branch][n]=-z*(previous?.amps[id] ?? 0);
        }
        branch++;
      }
    }
    for(let i=0;i<n;i++) {
      let pivot=i;
      for(let j=i+1;j<n;j++) if(Math.abs(m[j][i])>Math.abs(m[pivot][i])) pivot=j;
      [m[i],m[pivot]]=[m[pivot],m[i]];
      const d=m[i][i];
      if(Math.abs(d)<1e-13) throw Error('无法唯一求解，请检查浮空节点、接地及电源与电感构成的回路。');
      for(let j=i;j<=n;j++) m[i][j]/=d;
      for(let r=0;r<n;r++) if(r!==i) {
        const f=m[r][i];
        for(let j=i;j<=n;j++) m[r][j]-=f*m[i][j];
      }
    }
    const volts=Object.fromEntries(pins.map(k=>[k,m[index(k)]?.[n] ?? 0]));
    const amps={};
    branch=nodes.length;
    for(const {id,type} of parts) {
      if(type==='V'||type==='L') amps[id]=m[branch++][n];
      if(currents[id]) amps[id]=currents[id].g*(volts[id+'.0']-volts[id+'.1'])+currents[id].offset;
    }
    if(![...Object.values(volts),...Object.values(amps)].every(Number.isFinite)) throw Error('计算溢出，请检查参数。');
    return {volts,amps};
  }
}

function transient(circuit, durationMs, pulse=false) {
  if(!(durationMs>=0.001 && durationMs<=100000)) throw Error('时长范围为 0.001 至 100000 ms。');
  const frames=[];
  let previous=null;
  for(let step=1;step<=500;step++) {
    previous=solveDC(circuit,durationMs/500000,previous,pulse && step>250?0:1);
    frames.push(previous);
  }
  return frames;
}
if(typeof document!=='undefined') (()=>{
  const el=id=>document.getElementById(id);
  const dialog=el('bench'), board=el('dc-board'), field=el('dc-value');
  const sample=()=>({parts:[
    {id:'V1',type:'V',x:180,y:200,value:12,vertical:true},
    {id:'R1',type:'R',x:460,y:80,value:2000},
    {id:'R2',type:'R',x:760,y:200,value:1000,vertical:true},
    {id:'G1',type:'G',x:460,y:340}
  ],wires:[['V1.0','R1.0'],['R1.1','R2.0'],['R2.1','G1.0'],['G1.0','V1.1']]});
  let circuit=sample(), selected='R1', pending=null, drag=null;
  const specs={V:['V',5,-10000,10000],R:['Ω',1000,0.001,1e9],C:['µF',10,0.0001,1e6],L:['mH',100,0.001,1e6],D:['V',0.7,0,10]};
  const probe=el('probe'), cursor=el('cursor'), wave=el('wave'), reading=el('reading');
  let frames=[], signature='', series=[], unit='';
  function clearTrace(message='选择测量通道，点击运行瞬态') {
    frames=[]; series=[]; wave.replaceChildren(); cursor.disabled=true; reading.textContent=message;
  }
  function syncChannels() {
    const key=JSON.stringify([circuit.parts.map(p=>[p.id,p.value]),circuit.wires]);
    if(key===signature) return;
    signature=key;
    clearTrace();
    const old=probe.value;
    probe.replaceChildren();
    for(const {id,type} of circuit.parts) {
      if(type==='G') continue;
      probe.add(new Option(id+' 两端电压',id+':U'));
      probe.add(new Option(id+' 电流',id+':I'));
      probe.add(new Option(id+' 左/上对地',id+':0'));
      probe.add(new Option(id+' 右/下对地',id+':1'));
    }
    if([...probe.options].some(o=>o.value===old)) probe.value=old;
    el('trace').disabled=!probe.value;
  }
  function readCursor() {
    if(!series.length) return;
    const i=Number(cursor.value);
    el('marker').setAttribute('transform','translate('+(10+300*i/500)+' 0)');
    reading.textContent=fmt(i*el('duration').valueAsNumber/500)+' ms   ·   '+fmt(series[i-1])+' '+unit;
  }
  function plot() {
    if(!frames.length) return;
    const [id,mode]=probe.value.split(':');
    unit=mode==='I'?'mA':'V';
    series=frames.map(({volts,amps})=>mode==='I'?amps[id]*1000:mode==='U'?volts[id+'.0']-volts[id+'.1']:volts[id+'.'+mode]);
    const low=Math.min(0,...series), high=Math.max(0,...series) || (low<0?0:1);
    const y=v=>126-100*(v-low)/(high-low);
    const points=series.map((v,i)=>(10+300*(i+1)/500)+','+y(v)).join(' ');
    wave.innerHTML='<path d="M10 26H310 M10 76H310 M10 126H310 M85 26V126 M160 26V126 M235 26V126" stroke="#39665d"/>'+
      '<path d="M10 '+y(0)+'H310" stroke="#88aba0"/><polyline points="'+points+'" fill="none" stroke="#67e8ca" stroke-width="2.4"/>'+
      '<path id="marker" d="M0 23V130" stroke="#ffd080" stroke-dasharray="4 3"/>'+
      '<g fill="#d5eee6" font-size="12"><text x="10" y="16">'+fmt(high)+' '+unit+'</text><text x="10" y="145">'+fmt(low)+' '+unit+'</text><text text-anchor="end" x="310" y="145">0 – '+el('duration').value+' ms</text></g>';
    cursor.disabled=false; readCursor();
  }
  function runTrace() {
    try {
      frames=transient(circuit,el('duration').valueAsNumber,el('drive').value==='pulse');
      plot();
    } catch(e) { clearTrace(e.message); }
  }
  el('trace').onclick=runTrace;
  el('duration').oninput=el('drive').onchange=()=>clearTrace();
  probe.onchange=plot; cursor.oninput=readCursor;
  wave.onpointerdown=e=>{
    if(!series.length) return;
    wave.setPointerCapture(e.pointerId);
    const x=new DOMPoint(e.clientX,e.clientY).matrixTransform(wave.getScreenCTM().inverse()).x;
    cursor.value=Math.round((x-10)*500/300); readCursor();
  };
  wave.onpointermove=e=>{if(wave.hasPointerCapture(e.pointerId)) wave.onpointerdown(e);};
  const history=[];
  const active=()=>circuit.parts.find(p=>p.id===selected);
  function save() {
    history.push(JSON.stringify(circuit));
    if(history.length>60) history.shift();
  }
  const fmt=v=>Number(v.toPrecision(5));
  function draw() {
    syncChannels();
    const p=active(), editable=p && p.type!=='G';
    el('dc-field').hidden=!editable;
    if(editable) {
      field.previousElementSibling.textContent=p.id+(p.type==='D'?' 阈值':'')+' ('+specs[p.type][0]+')';
      field.value=p.value;
    }
    el('rotate-dc').disabled=!editable;
    el('delete-dc').disabled=selected===null;
    el('undo-dc').disabled=!history.length;
    let result, message='';
    try { result=solveDC(circuit); } catch(e) { message=e.message; }
    const status=el('dc-status');
    status.textContent=pending?'已选 '+pending+'，请点击另一端点':message || '直流解  ·  '+Object.entries(result.amps).map(([k,v])=>k+'  '+fmt(v*1000)+' mA').join('    |    ');
    status.classList.toggle('warn',!!message && !pending);
    const pins={};
    const parts=circuit.parts.map(({id,type,x,y,vertical,value})=>{
      const g=type==='G', r=type==='R';
      const shape=g?'<path d="M0 0V16 M-18 16H18 M-12 23H12 M-5 30H5"/>':
        type==='C'?'<path d="M-60 0H-6 M-6 -20V20 M6 -20V20 M6 0H60"/>':
        type==='L'?'<path fill="none" d="M-60 0H-32 a8 14 0 0 1 16 0 a8 14 0 0 1 16 0 a8 14 0 0 1 16 0 a8 14 0 0 1 16 0 H60"/>':
        type==='D'?'<path d="M-60 0H-15 M-15 -17L15 0L-15 17Z M15 -17V17 M15 0H60"/>':
        r?'<path d="M-60 0H-30 M30 0H60"/><rect x="-30" y="-10" width="60" height="20"/>':
        '<path d="M-60 0H-23 M23 0H60"/><circle r="23"/><path d="M-16 0H-4 M-10 -6V6 M5 0H16"/>';
      for(const i of g?[0]:[0,1]) {
        const d=g?0:i?60:-60;
        pins[id+'.'+i]=[x+(vertical?0:d),y+(vertical?d:0),vertical];
      }
      return '<g data-id="'+id+'" transform="translate('+x+' '+y+')" stroke="'+(selected===id?'#d97706':'#243e38')+'" stroke-width="3" fill="#fffdf8">'+
        '<g transform="rotate('+(vertical?90:0)+')"><rect x="-46" y="-24" width="92" height="56" fill="transparent" stroke="none"/>'+shape+'</g>'+
        '<text stroke="none" fill="#243e38" text-anchor="middle" x="'+(vertical?55:0)+'" y="'+(g?47:vertical?4:32)+'">'+id+(g?'':' · '+value+' '+specs[type][0])+'</text></g>';
    }).join('');
    const paths=circuit.wires.map(([a,b],i)=>{
      const [x,y,v]=pins[a], [u,w]=pins[b];
      const d='M'+x+' '+y+(v?'V'+w+'H'+u:'H'+u+'V'+w);
      return '<g data-wire="'+i+'"><path d="'+d+'" stroke="transparent" stroke-width="14"/><path d="'+d+'" stroke="'+(selected===i?'#d97706':'#0f766e')+'" stroke-width="3"/></g>';
    }).join('');
    board.innerHTML=paths+parts+Object.entries(pins).map(([k,[x,y,v]])=>
      '<circle data-pin="'+k+'" cx="'+x+'" cy="'+y+'" r="7" fill="'+(pending===k?'#f59e0b':'white')+'" stroke="#0f766e" stroke-width="3"/>'+
      (result?'<text x="'+(v?x+12:x)+'" y="'+(v?y+5:y-13)+'" text-anchor="'+(v?'start':'middle')+'" fill="#0f766e">'+fmt(result.volts[k])+' V</text>':'')).join('');
  }
  function reset(next) {
    circuit=next; pending=selected=null; draw();
  }
  function place(p,x,y) {
    p.x=Math.max(100,Math.min(860,Math.round(x/20)*20));
    p.y=Math.max(80,Math.min(340,Math.round(y/20)*20));
  }
  function point(e) {
    return new DOMPoint(e.clientX,e.clientY).matrixTransform(board.getScreenCTM().inverse());
  }
  function insert(type,pt) {
    if(circuit.parts.length>=40) { el('dc-status').textContent='画布最多放置 40 个元件'; return; }
    save();
    let i=1;
    while(circuit.parts.some(p=>p.id===type+i)) i++;
    const p={type,id:type+i,value:specs[type]?.[1],vertical:type==='V'};
    if(!pt) {
      for(let j=0;j<20;j++) {
        pt={x:120+(j%5)*180,y:[200,80,340,260][Math.floor(j/5)]};
        if(!circuit.parts.some(o=>Math.abs(o.x-pt.x)<140 && Math.abs(o.y-pt.y)<100)) break;
      }
    }
    place(p,pt.x,pt.y); circuit.parts.push(p); selected=p.id; pending=null; draw();
  }
  dialog.querySelectorAll('[data-part]').forEach(btn=>{
    btn.onpointerdown=e=>{
      btn.setPointerCapture(e.pointerId);
      btn.onpointerup=end=>{
        const pt=point(end);
        if(pt.x>=0 && pt.x<=960 && pt.y>=0 && pt.y<=420) insert(btn.dataset.part,pt);
        else if(document.elementFromPoint(end.clientX,end.clientY)===btn) insert(btn.dataset.part);
      };
    };
    btn.onclick=e=>{ if(!e.detail) insert(btn.dataset.part); };
  });
  board.onpointerdown=e=>{
    const {pin}=e.target.dataset;
    const part=e.target.closest('[data-id]'), wire=e.target.closest('[data-wire]');
    selected=null;
    if(pin) {
      if(pending && pending!==pin && !circuit.wires.some(w=>w.includes(pin)&&w.includes(pending))) {
        save(); circuit.wires.push([pending,pin]);
      }
      pending=pending?null:pin;
    } else {
      pending=null;
      if(wire) selected=Number(wire.dataset.wire);
      if(part) {
        selected=part.dataset.id;
        const p=active(), pt=point(e);
        board.setPointerCapture(e.pointerId);
        drag={p,dx:p.x-pt.x,dy:p.y-pt.y};
      }
    }
    draw();
  };
  board.onpointermove=e=>{
    if(!drag) return;
    const pt=point(e);
    if(!drag.saved) {save(); drag.saved=true;}
    place(drag.p,pt.x+drag.dx,pt.y+drag.dy); draw();
  };
  board.onlostpointercapture=board.onpointerup=board.onpointercancel=()=>{drag=null;};
  field.onchange=()=>{
    const p=active(), v=field.valueAsNumber;
    if(!p) return;
    const [symbol,,min,max]=specs[p.type];
    if(!Number.isFinite(v) || v<min || v>max) {
      draw(); el('dc-status').textContent='数值未应用。范围 '+min+' 至 '+max+' '+symbol; return;
    }
    save(); p.value=v; draw();
  };
  el('rotate-dc').onclick=()=>{save(); active().vertical=!active().vertical; draw();};
  el('delete-dc').onclick=()=>{
    save();
    if(typeof selected==='number') circuit.wires.splice(selected,1);
    else {
      circuit.parts=circuit.parts.filter(p=>p.id!==selected);
      circuit.wires=circuit.wires.filter(w=>!w.some(k=>k.startsWith(selected+'.')));
    }
    reset(circuit);
  };
  el('undo-dc').onclick=()=>reset(JSON.parse(history.pop()));
  el('clear-dc').onclick=()=>{save(); reset({parts:[],wires:[]});};
  el('example-dc').onclick=()=>{save(); reset(sample());};
  dialog.querySelectorAll('[data-demo]').forEach(btn=>btn.onclick=()=>{
    const type=btn.dataset.demo, next=sample(), id=type+'1';
    next.parts[0].value=5;
    next.parts[1].value=type==='L'?100:1000;
    Object.assign(next.parts[2],{type,id,value:specs[type][1]});
    next.wires=next.wires.map(pair=>pair.map(pin=>pin.replace('R2',id)));
    save(); reset(next);
    el('drive').value=type==='C'?'pulse':'step';
    el('duration').value=type==='C'?100:5;
    probe.value=id+(type==='C'?':U':':I');
    cursor.value=100; runTrace();
  });
  el('open-bench').onclick=()=>{dialog.showModal(); pending=null; draw();};
  el('close-dc').onclick=()=>dialog.close();
})();
