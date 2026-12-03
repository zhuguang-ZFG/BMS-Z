"""Handwritten fraction for lesson three, shared by the movie and scrubber."""
from __future__ import annotations

from functools import lru_cache
from html import escape

import lesson_motion as pen


@lru_cache(maxsize=1)
def fraction_groups():
    ink = pen.BLUE
    return [
        pen.lettering('Vout = Vin ×', (22, 70), 35, ink),
        ((((375, 87), (534, 87)), ink, 4),),
        pen.lettering('R2', (427, 38), 34, ink),
        pen.lettering('R1+R2', (389, 107), 34, ink),
    ]


def player():
    return stroke_player(fraction_groups(), '跟笔尖写一遍分压式',
                         '笔绘示意。Vout 等于 Vin 乘以 R2 与两臂总阻值之比', start=1000)


def stroke_player(groups, heading, description, *, start, guides=''):
    paths = []
    for group in groups:
        for points, color, width in group:
            route = ' '.join(('M' if i == 0 else 'L')+f'{x:.2f} {y:.2f}' for i,(x,y) in enumerate(points))
            paths.append(f'<path class="ink-trace" d="{route}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>')
    return (f'''<article id="ink-sample"><h2>{escape(heading)}</h2>
<svg viewBox="0 0 640 168" role="img" aria-label="{escape(description,quote=True)}" style="display:block;width:100%;max-width:750px;background:#fffdf5">'''
        + guides + ''.join(paths) + '''<g id="ink-nib" style="display:none" pointer-events="none">
<path d="M0 0 L12 -15 L19 -4 Z" fill="#293b3a"/><rect x="12" y="-23" width="81" height="19" rx="5" fill="#176b73"/>
<text x="52" y="-9" fill="#fffdf5" text-anchor="middle" font-family="Microsoft YaHei,sans-serif" font-size="12">小电讲电路</text></g></svg>
<button id="ink-play" type="button">播放笔绘</button>
<label>笔绘进度 <input id="ink-progress" type="range" min="0" max="1000" value="''' + str(start) + '''"></label>
<script>(()=>{
const paths=[...document.querySelectorAll('#ink-sample .ink-trace')];
const nib=document.getElementById('ink-nib'),slider=document.getElementById('ink-progress'),button=document.getElementById('ink-play');
const lengths=paths.map(p=>p.getTotalLength()),lift=12,total=lengths.reduce((a,b)=>a+b,0)+lift*(paths.length-1);
let request=0;
function draw(value){
  let remaining=value*total,point=null;
  paths.forEach((path,i)=>{
    const len=lengths[i],traced=Math.max(0,Math.min(remaining,len));
    path.style.strokeDasharray=len+' '+(len+1);path.style.strokeDashoffset=len-traced;
    if(remaining>=0&&remaining<=len)point=path.getPointAtLength(traced);
    if(remaining>len&&remaining<len+lift&&i+1<paths.length){
      const a=path.getPointAtLength(len),b=paths[i+1].getPointAtLength(0),q=(remaining-len)/lift;
      point={x:a.x+(b.x-a.x)*q,y:a.y+(b.y-a.y)*q-4*Math.sin(Math.PI*q)};
    }
    remaining-=len+lift;
  });
  nib.style.display=point&&value<1?'':'none';
  if(point)nib.setAttribute('transform','translate('+point.x+' '+point.y+')');
  slider.value=Math.round(value*1000);
}
function stop(){cancelAnimationFrame(request);request=0;button.textContent='播放笔绘'}
draw(+slider.value/1000);
slider.addEventListener('input',()=>{stop();draw(+slider.value/1000)});
button.addEventListener('click',()=>{
  if(request){stop();return}
  const start=performance.now()-(+slider.value===1000?0:+slider.value/1000)*9000;
  button.textContent='暂停笔绘';
  function frame(now){const value=Math.min(1,(now-start)/9000);draw(value);if(value<1)request=requestAnimationFrame(frame);else stop()}
  request=requestAnimationFrame(frame);
});
})();</script></article>''')
