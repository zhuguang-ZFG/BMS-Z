"""Stage-two original SVG/PNG art for the approved second whiteboard batch.

No annotations, reveal preview or video. Curves come from book reports.
Visual brief: minimalist hand sketch, 1920x1080, #F5EBD7 paper, dark gray
lines, blue/orange accents only; no visible text/numbers/letters, photographic
detail, 3D, texture or decorative clutter. Keep lower 160px clear for subtitles.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

from gen_whiteboard_lineart import Drawing, INK, BLUE, ORANGE

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'assets/whiteboard/reference-labs-02'
PAPER = '#F5EBD7'
SOURCES = {'identifiability': ROOT/'bms-book/assets/evidence/identifiability-report.json',
           'opamp': ROOT/'analog/assets/labs/opamp-limits/report.json'}


class Art(Drawing):
    def group(self, name):
        self.items.append(f'<g id="{name}">')

    def end(self):
        self.items.append('</g>')

    def plot(self, points, color=BLUE, width=5, dash=None):
        self.path('M'+' L'.join(f'{x:.3f},{y:.3f}' for x,y in points), color,width,dash)

    def save(self, name):
        (OUT/f'{name}.svg').write_text('\n'.join(self.items+['</g></svg>'])+'\n',encoding='utf-8')


def lock(d,x,y,color=INK):
    d.path(f'M{x+14},{y+30} v-17 a21,21 0 0 1 42,0 v17',color,4)
    d.box(x,y+30,70,55,color,r=9)
    d.circle(x+35,y+53,5,color)
    d.line(x+35,y+58,x+35,y+69,color,3)


def rc_card(d,x,y,color,resistor_width):
    d.box(x,y,290,170,color,r=16)
    left,right=x+32,x+258
    d.line(left,y+52,right,y+52,INK,3)
    # Parallel R and C: intact junctions, same capacitor in both candidates.
    d.line(left,y+52,left,y+124,INK,3)
    d.line(right,y+52,right,y+124,INK,3)
    mid=x+145
    d.line(left,y+52,mid-resistor_width/2,y+52,color,4)
    # Erase the branch underneath the resistor body with paper fill.
    d.items.append(f'<rect x="{mid-resistor_width/2}" y="{y+33}" width="{resistor_width}" height="38" fill="{PAPER}" stroke="{color}"/>')
    d.line(mid+resistor_width/2,y+52,right,y+52,color,4)
    d.line(left,y+124,mid-11,y+124,INK,4)
    d.line(mid+11,y+124,right,y+124,INK,4)
    d.line(mid-11,y+102,mid-11,y+146,INK,4)
    d.line(mid+11,y+102,mid+11,y+146,INK,4)


def evidence_plot(d,report,which,x,y,w,h):
    block=report['training' if which=='short' else 'holdout']
    times=block['time_s']
    key='short_prediction_v' if which=='short' else 'holdout_prediction_v'
    vmax=.0018 if which=='short' else .04
    def point(t,v):
        return x+w*t/times[-1],y+h-h*v/vmax
    d.line(x,y-10,x,y+h,INK,3)
    d.line(x,y+h,x+w+12,y+h,INK,3)
    for candidate,color,dash in zip(report['candidates'],(BLUE,ORANGE),(None,'12 9'), strict=False):
        d.plot([point(t,v) for t,v in zip(times,candidate[key], strict=False)],color,5,dash)
    step=1 if which=='short' else 14
    for t,v in list(zip(times,block['observed_v'], strict=False))[::step]:
        px,py=point(t,v)
        d.circle(px,py,3.2,INK,INK)


def identifiability(report):
    d=Art('短窗难区分的冻结参数，在独立长脉冲中比较预测')
    d.group('short-pulse-and-observations')
    d.path('M110,180 H130 V130 H360 V180 H590',INK,4)
    evidence_plot(d,report,'short',130,275,460,250)
    d.end()
    d.group('candidate-rc-cards')
    rc_card(d,765,185,BLUE,75)
    rc_card(d,765,425,ORANGE,130)
    d.end()
    d.group('freeze-and-independent-pulse')
    d.path('M790,650 Q910,688 1030,650',INK,3)
    lock(d,875,682)
    d.arrow(1085,350,1200,350)
    d.path('M1240,180 H1260 V130 H1360 V180 H1760',INK,4)
    d.end()
    d.group('holdout-predictions')
    evidence_plot(d,report,'holdout',1260,275,500,250)
    d.end()
    d.group('fresh-reserved-data')
    # Separate sealed records: no feedback arrow to the completed holdout score.
    d.path('M1475,685 v-22 h258 v155 h-20',INK,3)
    d.box(1450,690,260,155,INK,r=10)
    d.path('M1460,705 L1580,785 L1700,705',INK,4)
    lock(d,1545,772)
    d.end()
    d.save('scene-01-identifiability')


def model_wave(d,row,x,y,w,h):
    samples=row['waveform']
    t0,t1=samples[0][0],samples[-1][0]
    amplitude=row['amplitude_v']
    # Both traces share the same amplitude scale within a panel. Different
    # panels are normalized by input amplitude; explain this in native captions.
    for col,color,dash in ((1,INK,'8 9'),(2,BLUE,None)):
        d.plot([(x+w*(p[0]-t0)/(t1-t0),y-h*p[col]/amplitude) for p in samples],color,4,dash)


def opamp(report):
    d=Art('扫频、同频改幅度与斜率检查，分开运放失真原因')
    d.group('small-signal-frequency-sweep')
    # One amplifier channel, no textual pin signs or part-number labels.
    d.path('M145,130 h55 M200,95 l65,35 -65,35 Z M265,130 h65',INK,4)
    # Equal 0.5ms time spans, same input amplitude: 0.5 versus 5 cycles.
    for frequency,mid in ((1000,285),(10000,475)):
        pole=report['config']['pole_hz']
        gain=1/math.sqrt(1+(frequency/pole)**2)
        phase=math.atan(frequency/pole)
        for color,g,p,dash in ((INK,1,0,'8 9'),(BLUE,gain,phase,None)):
            d.plot([(130+460*i/500,mid-62*g*math.sin(2*math.pi*frequency*.0005*i/500-p)) for i in range(501)],color,4,dash)
    d.end()
    d.group('same-frequency-large-signal')
    d.arrow(650,315,720,315)
    d.path('M995,80 v95 M995,80 l-18,22 M995,80 l18,22 M995,175 l-18,-22 M995,175 l18,-22',ORANGE,4)
    model_wave(d,report['rows'][3],775,340,440,155)
    # Local slope guide is distinct from the waveform.
    d.path('M870,555 h90 v-65 M870,555 l90,-65',ORANGE,4)
    d.end()
    d.group('same-frequency-reduced-signal')
    d.arrow(1260,315,1330,315)
    d.path('M1600,80 v35 M1600,115 l-16,-18 M1600,115 l16,-18 M1600,175 v-35 M1600,140 l-16,18 M1600,140 l16,18',ORANGE,4)
    model_wave(d,report['rows'][1],1380,340,440,88)
    d.end()
    d.group('separate-clipping-observation')
    d.path('M125,665 h495 v210 H125 Z',INK,3,'11 11')
    points=[]
    for i in range(200):
        value=max(-.55,min(.55,math.sin(i/199*math.pi*4)))
        points.append((155+330*i/199,770-95*value))
    d.plot(points,ORANGE,5)
    # Supply boundary indicator; the clipping inset is not model output.
    d.line(540,707,580,707,INK,4)
    d.line(540,831,580,831,INK,4)
    d.line(560,723,560,815,INK,3)
    d.end()
    d.group('cross-check-slope-amplitude-and-conditions')
    d.path('M855,830 h140 M855,830 v-105 M855,830 l140,-105',INK,4)
    d.path('M1160,700 v145 M1138,725 l22,-25 22,25 M1138,820 l22,25 22,-25',ORANGE,4)
    d.box(1430,700,210,145,INK,r=14)
    d.circle(1490,767,30,INK)
    d.line(1490,767,1509,749,BLUE,4)
    d.line(1562,740,1604,740,INK,4)
    d.line(1562,793,1604,793,INK,4)
    d.end()
    d.save('scene-02-opamp-limits')


def render_and_check():
    from playwright.sync_api import sync_playwright
    from PIL import Image, ImageDraw, ImageFont
    import numpy as np
    rows=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='msedge')
        page=browser.new_page(viewport={'width':1920,'height':1080},device_scale_factor=1)
        for name in ('scene-01-identifiability','scene-02-opamp-limits'):
            svg=OUT/f'{name}.svg'
            tree=ET.fromstring(svg.read_text(encoding='utf-8'))
            assert all(e.tag.split('}')[-1] not in ('text','image','foreignObject') for e in tree.iter())
            for element in tree.iter():
                for key,value in element.attrib.items():
                    assert not key.endswith('href')
                    if key in ('fill','stroke'):
                        assert value in (PAPER,INK,BLUE,ORANGE,'none')
            page.goto(svg.as_uri(),wait_until='load')
            page.locator('svg').screenshot(path=str(OUT/f'{name}.png'))
            pixels=np.asarray(Image.open(OUT/f'{name}.png').convert('RGB'))
            assert pixels.shape==(1080,1920,3)
            paper=np.array([245,235,215])
            assert np.all(pixels[920:]==paper), 'Subtitle area is not clear'
            assert np.all(pixels[:30]==paper) and np.all(pixels[:,:30]==paper) and np.all(pixels[:,-30:]==paper)
            rows.append({'scene':name,'width':1920,'height':1080,'no_visible_text':True,
                         'subtitle_area_y':920,'bottom_clear_pixels':160,
                         'sha256':{ext:hashlib.sha256((OUT/f'{name}.{ext}').read_bytes()).hexdigest() for ext in ('svg','png')}})
        browser.close()
    sheet=Image.new('RGB',(1200,1480),'#fffaf0')
    draw=ImageDraw.Draw(sheet)
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',30)
    for i,(row,title) in enumerate(zip(rows,('01 先冻结参数，再检验预测','02 扫频、改幅度、测斜率'), strict=False)):
        y=i*740
        draw.text((30,y+20),title,font=font,fill=INK)
        scene=Image.open(OUT/f'{row["scene"]}.png').convert('RGB').resize((1152,648),Image.Resampling.LANCZOS)
        sheet.paste(scene,(24,y+75))
    sheet.save(OUT/'lineart-contact-sheet.png')
    record={'stage':2,'status':'awaiting_lineart_confirmation','source_reports':{
        k:{'path':v.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(v.read_bytes()).hexdigest()} for k,v in SOURCES.items()},'scenes':rows}
    (OUT/'lineart-validation.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('PASS: two 1920x1080 source drawings, text-free, 160px subtitle space; contact sheet ready')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--render',action='store_true')
    args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    identifiability(json.loads(SOURCES['identifiability'].read_text(encoding='utf-8')))
    opamp(json.loads(SOURCES['opamp'].read_text(encoding='utf-8')))
    if args.render:
        render_and_check()
    else:
        print('Two SVG drawings generated. Use --render to export PNG and review sheet.')
