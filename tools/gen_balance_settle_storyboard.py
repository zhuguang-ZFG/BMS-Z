"""Deterministic chapter 9 switch-off panels; --render refreshes all WebP copies.

Uses the chapter's single-RC model and the existing handraw animation exporter.
Raster rendering requires local Playwright/Edge and Pillow, no remote service.
"""
from __future__ import annotations

import argparse
from html import escape
from io import BytesIO
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'bms-book/code'))
from balance_settle_window import polarization_after_off, tail_wait_s  # noqa: E402 -- repository script path

INK = '#003153'
RED = '#E34234'


def text(x, y, value, size=19, color=INK, anchor='start'):
    return (f'<text x="{x:g}" y="{y:g}" font-size="{size}" fill="{color}" '
            f'text-anchor="{anchor}">{escape(value)}</text>')


def panel(number):
    initial = 1000 * polarization_after_off(0)
    wait = tail_wait_s(initial / 1000, .002, 45)
    notes = [
        '① 导通稳态：欧姆项18 mV + 极化2.7 mV；仅由此均衡电流建立。',
        '② 理想关断：18 mV欧姆项立即消失；2.7 mV极化状态连续。',
        '③ 一个τ后仍剩36.8%，但初值只有2.7 mV：残差约0.993 mV。',
        '④ 13.50 s只让这个孤立尾项到2 mV；不是整条测量链的稳定时间。',
        '⑤ 还要检查AFE/滤波、开关稳定与此前包电流留下的极化。',
    ]
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="560" viewBox="0 0 960 560" role="img" aria-labelledby="title desc">',
             '<title id="title">均衡关断：欧姆跳变与极化尾分开</title>',
             '<desc id="desc">180mA、有效欧姆电阻100mΩ、R1为15mΩ、C1为3000F。'
             '长时均衡且此前无其他极化。18mV欧姆项在关断时消失；极化初值2.7mV，'
             '45秒后0.993mV，13.50秒到2mV。左右纵轴不同。</desc>',
             '<defs><filter id="w"><feTurbulence type="fractalNoise" baseFrequency="0.05" numOctaves="2" seed="11" result="n"/><feDisplacementMap in="SourceGraphic" in2="n" scale="1.4"/></filter></defs>',
             '<rect width="960" height="560" fill="#f6f1e3"/>',
             '<g font-family="KaiTi, Microsoft YaHei, sans-serif">',
             text(40, 48, '关断后留下的是极化，不是全部导通压降', 29),
             text(40, 84, '180 mA · 100 mΩ欧姆项 · R1=15 mΩ · C1=3000 F · 合成单RC', 20),
             text(60, 126, '总偏低 / mV：关断附近', 19),
             text(478, 126, '极化偏低 / mV：关断后的慢尾', 19)]
    # Two explicitly different scales avoid concealing the small polarization.
    y0 = 370
    for value in (0, 10, 20):
        y = y0 - value * 9
        parts += [text(78,y+6,str(value),17,anchor='end'),
                  f'<path d="M90,{y} H390" stroke="{INK}" opacity=".16"/>']
    parts += [f'<path d="M90,155 V370 H390" fill="none" stroke="{INK}"/>',
              text(150,400,'导通',18,anchor='middle'),text(315,400,'关断后',18,anchor='middle')]
    end = f' H235 V{y0-initial*9:g} H385' if number >= 2 else ' H235'
    parts += [f'<path d="M100,{y0-(18+initial)*9:g}{end}" fill="none" stroke="{INK}" stroke-width="3" filter="url(#w)"/>',
              text(109,164,'20.7 mV',18)]
    if number >= 2:
        parts += [text(257,274,'立即跳回18 mV',18), text(273,329,'2.7 mV',18)]
    def px(t): return 500 + t * 400 / 135
    def py(v): return 370 - v * 70
    for value in (0, 1, 2, 3):
        parts += [text(486,py(value)+6,str(value),17,anchor='end'),
                  f'<path d="M500,{py(value)} H900" stroke="{INK}" opacity=".16"/>']
    parts += [f'<path d="M500,150 V370 H900" fill="none" stroke="{INK}"/>']
    for t in (0,45,90,135):
        parts.append(text(px(t),400,str(t),17,anchor='middle'))
    parts.append(text(900,426,'关断后时间 / s',17,anchor='end'))
    if number >= 2:
        points = [(px(t),py(1000*polarization_after_off(t))) for t in range(136)]
        d = 'M'+' L'.join(f'{x:.3f},{y:.3f}' for x,y in points)
        parts.append(f'<path id="polarization-tail" d="{d}" fill="none" stroke="{INK}" stroke-width="2.6"/>')
    if number >= 3:
        parts += [f'<circle cx="{px(45)}" cy="{py(1000*polarization_after_off(45))}" r="4" fill="{INK}"/>',
                  text(671,283,'45 s：0.993 mV',18)]
    if number >= 4:
        parts += [f'<path d="M500,{py(2)} H900" stroke="{RED}" stroke-dasharray="6 5"/>',
                  f'<circle cx="{px(wait)}" cy="{py(2)}" r="5" fill="{RED}"/>',
                  text(637,211,'13.50 s 到 2 mV',18,RED)]
    parts += [text(40,465,notes[number-1],20),
              text(40,502,'另一串已静置时：30 mV的OCV差，理想关断后为30−2.7=27.3 mV。',19),
              text(40,537,'原理示意 / 非实拍；无此前极化、恒定均衡足够久；真实等待需验证总误差预算。',18),
              '</g></svg>']
    return '\n'.join(parts)+'\n'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=ROOT/'docs/circuits/handraw/storyboard/balance-settle-window')
    parser.add_argument('--render',action='store_true')
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    for n in range(1,6):
        (args.out/f'frame-{n:02d}.svg').write_text(panel(n),encoding='utf-8',newline='\n')
    if args.render:
        from PIL import Image
        from playwright.sync_api import sync_playwright
        from export_handraw_animation import export_slug
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='msedge',headless=True)
            page=browser.new_page(viewport={'width':960,'height':560},device_scale_factor=1)
            for n in range(1,6):
                path=args.out/f'frame-{n:02d}.svg'
                page.goto(path.resolve().as_uri())
                image=Image.open(BytesIO(page.locator('svg').screenshot())).convert('RGB')
                image.save(path.with_suffix('.webp'),format='WEBP',quality=97)
            browser.close()
        entry={'slug':'balance-settle-window','frames':[
            str((args.out/f'frame-{n:02d}.webp').resolve()) for n in range(1,6)]}
        export_slug(ROOT,entry)
        shutil.copyfile(ROOT/'docs/circuits/handraw/exports/balance-settle-window-end.webp',
                        ROOT/'bms-book/assets/print/balance-settle-window.webp')
    print('Generated five panels; 18mV step, 2.7mV tail, 45s tau.')


if __name__=='__main__':
    main()
