export default function({parentElement:root, data, setTriggerValue}) {
  const {center, neighbors, focused} = data;
  // Only static markup. All imported strings go through textContent.
  root.innerHTML = `<style>
  *{box-sizing:border-box}
  .sky{position:relative;height:564px;overflow:hidden;border:1px solid #273346;border-radius:18px;
    background:radial-gradient(ellipse at 50% 48%,#162840 0%,#0b1424 36%,#050914 74%);color:#f4e4bd;
    font:12px system-ui;container-type:inline-size}
  .sky>svg,canvas{position:absolute;width:100%;height:100%;inset:0;pointer-events:none}
  .tag{position:absolute;left:18px;top:16px;letter-spacing:2px;font:10px monospace;color:#a9bbd1}
  .pair{display:flex;position:absolute;top:39px;left:50%;transform:translateX(-50%);gap:30px}
  .pair{filter:drop-shadow(0 0 11px #d89b4466)}.eye{width:78px;height:28px;clip-path:polygon(0 55%,12% 29%,26% 11%,47% 4%,65% 10%,83% 27%,100% 53%,80% 79%,62% 93%,46% 97%,23% 86%,9% 70%);display:grid;place-items:center;
    background:radial-gradient(ellipse,#fff7d4,#eca94f 54%,#6c4820 71%);animation:blink 6.8s infinite}
  .iris{border-radius:50%;width:19px;height:19px;background:radial-gradient(circle at 34% 23%,white 5%,transparent 14%),
    radial-gradient(circle,#080d15 41%,#b07732 46%,#391f0e 75%);transition:translate .24s}
  @keyframes blink{0%,45%,49%,100%{transform:scaleY(1)}47%{transform:scaleY(.035)}}
  .core{position:absolute;top:48%;left:50%;transform:translate(-50%,-50%);width:24%;display:grid;justify-items:center;
    text-align:center;gap:8px;overflow-wrap:anywhere;font-weight:600;font-size:clamp(12px,1.8cqw,17px)}
  .core i{width:35px;height:35px;border-radius:50%;background:radial-gradient(circle,#fffcec 8%,#ffca66 35%,#a86424 70%);
    box-shadow:0 0 14px #ffd678,0 0 48px #c38737,0 0 0 12px #edc57726,0 0 0 19px #edc57715;margin-bottom:12px}
  .core strong{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden;text-shadow:0 1px 5px black}
  small{font:10px monospace;letter-spacing:.6px;color:#abc0d5}
  button{position:absolute;transform:translateY(-50%);width:31%;max-width:275px;border:1px solid #273952;
    border-radius:12px;padding:11px 15px;text-align:left;background:#101d30;color:#ecf3ff;cursor:pointer}
  button:hover,button:focus-visible{background:#1b3048;border-color:#e6b45e;outline:none}
  button::after{content:"";position:absolute;top:calc(50% - 5px);right:-6px;width:10px;height:10px;
    border-radius:50%;background:var(--tone);box-shadow:0 0 13px var(--tone)}
  .right::after{left:-6px}
  button span,button small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  button span{font:600 14px system-ui;margin:4px 0}
  button small:first-child{color:var(--tone);text-transform:uppercase}
  .hand{position:absolute;bottom:-5px;left:50%;width:102px;height:148px;transform:translateX(-50%);
    filter:drop-shadow(0 0 7px #d9964266);animation:lift .55s ease-out}
  @keyframes lift{from{translate:0 65px;opacity:0}}
  .wires{animation:pull .65s ease-out}
  @keyframes pull{from{opacity:0}}
  @container(max-width:550px){button{padding:10px 7px}button span{font-size:12px}.tag{font-size:9px}.core small{letter-spacing:0;font-size:9px}}
  @media(prefers-reduced-motion:reduce){.eye,.hand,.wires{animation:none}.iris{transition:none}}
  </style>
  <div class="sky"><canvas></canvas><div class="tag"></div>
  <div class="pair"><div class="eye"><div class="iris"></div></div><div class="eye"><div class="iris"></div></div></div>
  <svg class="wires" fill="none"></svg>
  <div class="core"><i></i><strong></strong><small></small></div>
  <div class="hand"><svg viewBox="0 0 102 148">
  <defs><linearGradient id="bronze" x2=".85" y2=".4"><stop stop-color="#936633"/><stop offset=".5" stop-color="#38291f"/><stop offset="1" stop-color="#10101b"/></linearGradient></defs>
  <g fill="url(#bronze)" stroke="#edbc6e" stroke-width="1.4" stroke-linecap="round">
  <path d="M32 150 L31 123 Q13 101 9 79 Q6 66 13 65 Q20 63 26 79 L36 89 L43 17 Q44 5 51 5 Q58 5 58 15 L58 62 Q66 55 72 66 Q83 62 86 76 Q97 74 96 89 L92 111 L80 131 L79 150"/>
  <path d="M58 62 L56 87 Q60 98 69 89 L72 66 M69 89 Q74 104 83 94 L86 76 M83 94 Q89 104 94 96 M36 89 Q51 96 49 115 M44 32 L56 33 M43 51 L54 52 M33 128 Q58 139 80 132 M34 133 Q58 144 79 137" fill="none"/>
  <circle cx="51" cy="6" r="3" fill="#fff3c3"/></g></svg></div></div>`;
  const sky=root.querySelector('.sky'), wires=sky.querySelector('.wires'), core=sky.querySelector('.core');
  sky.querySelector('.tag').textContent=focused?'02   /   ISOLATED LEAD':'01   /   WEB';
  core.querySelector('strong').textContent=center.label;
  core.title=center.label;
  core.querySelector('small').textContent=center.count+' LINKS';
  sky.querySelector('.hand').hidden=!focused;
  const cards=neighbors.map((n,i)=>{
    const right=i%2, count=Math.ceil((neighbors.length-right)/2), row=Math.floor(i/2);
    const b=document.createElement('button');
    b.className=right?'right':'left';
    b.style[right?'right':'left']='3%';
    b.style.top=(287+(row-(count-1)/2)*108)+'px';
    b.style.setProperty('--tone',n.kind==='record'?'#84bbff':n.kind==='case'?'#efc578':'#77e0cb');
    for(const [tag,txt] of [['small',n.relation],['span',n.label],['small',n.source||n.group+' · '+n.count+' links']]){
      const t=document.createElement(tag);t.textContent=txt;b.append(t);
    }
    b.title=[n.label,n.group,n.source].join(' · ');
    b.onclick=()=>setTriggerValue('pick',n.id);
    sky.append(b);return b;
  });
  const irises=sky.querySelectorAll('.iris');
  sky.onpointermove=e=>{
    const rect=sky.getBoundingClientRect();
    irises.forEach(x=>x.style.translate=((e.clientX-rect.left)/rect.width-.5)*22+'px '+Math.min(4,(e.clientY-rect.top)/95)+'px');
  };
  function draw(){
    const w=sky.clientWidth,h=sky.clientHeight,x=w/2,y=core.offsetTop-core.offsetHeight/2+17;
    const cv=sky.querySelector('canvas');cv.width=w;cv.height=h;
    const c=cv.getContext('2d');
    for(let i=1;i<=4;i++){
      c.beginPath();c.ellipse(x,h*.48,w*(.125+.08*i),74+i*41,-.12,0,Math.PI*2);
      c.strokeStyle="rgba(125,168,219,.12)";c.stroke();
    }
    for(let i=1;i<3100;i++){
      c.fillStyle='rgba(183,212,255,'+(.1+i%7*.07)+')';
      c.fillRect((Math.sin(i*1.9)*847%1+.5)*w,(Math.cos(i*5)*817%1+.5)*h,1.3,1.3);
    }
    for(let i=1;i<=2300;i++){
      const a=i*2.39996,r=(i%173)/173,d=w*(.07+.37*r);
      c.fillStyle="rgba(126,173,240,"+(.08+.23*(1-r))+")";
      c.fillRect(x+Math.cos(a)*d,h*.48+Math.sin(a)*d*.33+Math.sin(i*53)*22-Math.cos(a)*d*.12,1,1);
    }
    wires.replaceChildren();
    function line(path,col,width=1){
      const p=document.createElementNS('http://www.w3.org/2000/svg','path');
      p.setAttribute('d',path);p.setAttribute('stroke',col);p.setAttribute('stroke-width',width);wires.append(p);
    }
    cards.forEach((b,i)=>{
      const end=b.offsetLeft+(i%2?0:b.offsetWidth),dy=b.offsetTop;
      line('M'+x+' '+y+' C'+(x+(end-x)*.64)+' '+y+' '+(end+(x-end)*.42)+' '+dy+' '+end+' '+dy,'#6493b9aa',1.3);
    });
    if(focused)for(const d of [-1,1]){
      const bend=Math.min(95,w*.144)*d;
      line('M'+x+' '+(h-137)+' Q'+(x+bend*1.8)+' '+(y+44)+' '+x+' '+y,'#f1bd69cc',1.25);
    }
  }
  const observer=new ResizeObserver(draw);observer.observe(sky);draw();
  return ()=>observer.disconnect();
}
