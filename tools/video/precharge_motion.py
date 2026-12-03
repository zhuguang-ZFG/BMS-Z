"""M04 instrument rails, animated by the same source clock as its diagrams.

Composition stays in compose.py. These are explanatory instruments, not field
measurements: physical values come from the book's ideal RC model.
"""
from __future__ import annotations

from functools import lru_cache
from PIL import Image, ImageDraw

import common
import precharge_visuals as visuals

PAPER='#eee8d9'
INK='#293b3a'
BLUE='#176b73'
GOLD='#ac7b21'
RED='#b84745'
MUTED='#71827b'


@lru_cache(maxsize=1)
def parameters():
    return visuals.example()


def state(source: str, seconds: float) -> dict:
    phase=min(1.,max(0.,(seconds-.8)/5.2))
    t=.8*phase
    p=parameters()
    voltage=visuals.model.bus_voltage_v(t,p['pack_v'],p['resistance_ohm'],p['capacitance_f'])
    if source.endswith(('question.svg','timeout.svg')):
        voltage=40.
    return {'voltage':voltage,'time':t,'current':(400-voltage)/170,
            'permit':seconds>=3.,'command':seconds>=4.6,
            'k1':seconds>=6.4,'k2':seconds<8.2}


def rail(title: str):
    img=Image.new('RGB',(300,600),PAPER)
    d=ImageDraw.Draw(img)
    d.rounded_rectangle((1,1,298,598),radius=18,outline='#c1baaa',width=2)
    d.text((22,22),title,font=common.font('bold',26),fill=BLUE)
    d.line((22,72,278,72),fill='#c1baaa',width=2)
    return img,d


def label(d,y,text,color=INK,size=23):
    d.text((24,y),text,font=common.font('text',size),fill=color)


def meter(d,voltage):
    d.rounded_rectangle((22,100,278,222),radius=12,fill='#d5dfd5',outline=MUTED,width=2)
    d.text((150,150),f'{voltage:5.1f}',font=common.font('mono',52),fill=BLUE,anchor='mm')
    d.text((254,204),'V',font=common.font('bold',24),fill=BLUE,anchor='rs')
    d.line((40,250,260,250),fill=MUTED,width=3)
    d.line((40,250,40+220*min(1,voltage/400),250),fill=GOLD,width=10)
    label(d,280,'Ubus · 母线电压',BLUE)


def circuit(d,s,t):
    # A separate compact topology. Dots denote conventional-current direction,
    # not particle speed or measured current; branch states follow the source.
    x0,x1=38,262
    d.line([(x0,165),(x0,380),(x1,380),(x1,165)],fill=INK,width=3)
    d.line([(x0,165),(96,165)],fill=INK,width=3)
    d.line([(138,165),(165,165)],fill=INK,width=3)
    zig=[(165,165),(173,152),(184,178),(195,152),(206,178),(215,165),(x1,165)]
    d.line(zig,fill=GOLD,width=3)
    d.line([(x0,265),(96,265)],fill=INK,width=3)
    d.line([(138,265),(x1,265)],fill=INK,width=3)
    for y,closed,name in ((165,s['k2'],'K2'),(265,s['k1'],'K1')):
        d.line([(96,y),(138,y if closed else y-22)],fill=BLUE,width=4)
        for x in (96,138):
            d.ellipse((x-4,y-4,x+4,y+4),fill=PAPER,outline=INK,width=2)
        d.text((101,y-55),name,font=common.font('bold',23),fill=BLUE)
    d.text((166,197),'170 Ω',font=common.font('mono',20),fill=GOLD)
    # No precharge dots once K1 has taken the main path.
    if s['k2'] and not s['k1']:
        y=165
    elif s['k1']:
        y=265
    else:
        y=None
    if y is not None:
        for k in range(3):
            x=x0+((t*.24+k/3)%1)*(x1-x0)
            if 90<x<145 and not s['k1']:
                continue
            d.ellipse((x-4,y-4,x+4,y+4),fill=GOLD)
    label(d,410,'电流方向示意',GOLD,22)
    label(d,450,'不表示实测电流',MUTED,20)
    label(d,480,'不表示器件动作时限',MUTED,20)


def instruments(beat,source_t,local_t):
    source=beat.get('svg') or ''
    s=state(source,source_t)
    left,ld=rail('算例观测台')
    right,rd=rail('跟着证据走')
    if source.endswith('permit.svg'):
        circuit(ld,s,local_t)
        rows=[('全部许可成立',s['permit']),('K1 命令发出',s['command']),
              ('主路径动作确认',s['k1']),('再断开 K2',not s['k2'])]
        for i,(name,on) in enumerate(rows):
            y=115+i*100
            rd.ellipse((24,y,42,y+18),fill=BLUE if on else '#b9b9ab')
            rd.text((54,y-6),name,font=common.font('text',22),fill=BLUE if on else MUTED)
        label(rd,532,'命令与确认分开',GOLD,22)
    elif source.endswith('energy.svg'):
        t=visuals.calculated()['t95']*min(1,source_t/6.)
        energy=visuals.model.energy_ledger_j(t,400,170,.001)
        label(ld,100,'到 95% 的能量去向',BLUE,22)
        for x,k,title,col in ((62,'resistor_j','阻热',GOLD),(187,'capacitor_j','容储',BLUE)):
            value=energy[k]
            ld.rounded_rectangle((x,184,x+52,430),radius=8,fill='#dcd7c7')
            ld.rectangle((x,430-240*value/80,x+52,430),fill=col)
            ld.text((x+26,146),title,font=common.font('bold',25),fill=col,anchor='mm')
            ld.text((x+26,470),f'{value:.1f} J',font=common.font('mono',23),fill=col,anchor='mm')
        label(ld,532,'源供 = 阻热 + 容储',GOLD,21)
        label(rd,120,'刚接通',BLUE,28)
        label(rd,185,'I₀ ≈ 2.35 A',BLUE,28)
        label(rd,245,'P₀ ≈ 941 W',GOLD,28)
        label(rd,350,'电阻选型还要核对',INK,22)
        for i,txt in enumerate(('脉冲承受','重复发热','电压限制')):
            label(rd,400+i*46,'· '+txt,GOLD)
    elif source.endswith('evidence.svg'):
        label(ld,112,'一条“已发送”',BLUE,28)
        label(ld,163,'能证明到哪里？',INK,26)
        names=['命令请求','辅助机构','主路径观测','来源与时间']
        phase=min(3,int(source_t/1.4))
        for i,name in enumerate(names):
            y=252+i*63
            if i==phase:
                ld.rounded_rectangle((18,y-5,282,y+44),radius=6,fill='#e6d3a0')
            label(ld,y,f'{i+1:02d}  {name}',BLUE if i==phase else MUTED)
        for i,txt in enumerate(('来源清楚','时间有效','相互印证')):
            label(rd,140+i*110,txt,BLUE,30)
        label(rd,508,'有记录 ≠ 已获许可',GOLD,21)
    else:
        meter(ld,s['voltage'])
        fault=source.endswith(('question.svg','timeout.svg'))
        if fault:
            label(ld,345,'异常示意 ≈ 40 V',GOLD,23)
            label(ld,400,'不是产品阈值',MUTED,22)
            label(ld,478,'K1 保持打开',RED,27)
            if source.endswith('question.svg'):
                label(ld,535,'先修：RC、测量与保护',MUTED,19)
        else:
            label(ld,350,f't = {s["time"]:.3f} s',BLUE,27)
            label(ld,406,f'ΔU = {400-s["voltage"]:.1f} V',GOLD,24)
            label(ld,470,'理想无负载算例',MUTED,22)
        for i,(value,name) in enumerate((('400 V','理想恒压源'),('1 mF','母线电容 Cdc'),('170 Ω','预充电阻 Rpre'))):
            y=110+i*125
            label(rd,y,value,BLUE,34)
            label(rd,y+49,name,MUTED,21)
        label(rd,518,'电压比例不授权合闸',RED,21)
    return left,right


def draw(img,geo,beat,local_t,source_t):
    if not beat.get('svg'):
        return
    left,right=instruments(beat,source_t,local_t)
    if geo.portrait:
        # Horizontal instruments above/below the full uncropped circuit.
        # Each rail is reflowed into a landscape ribbon, retaining readable type.
        for index,(src,y) in enumerate(((left,286),(right,1160))):
            ribbon=Image.new('RGB',(960,140),PAPER)
            ribbon.paste(src.crop((15,15,285,78)).resize((270,63)),(18,35))
            d=ImageDraw.Draw(ribbon)
            source=beat.get('svg','')
            st=state(source,source_t)
            if source.endswith('permit.svg'):
                text=('K1 已确认' if st['k1'] else 'K1 待确认')+'   /   '+('K2 合' if st['k2'] else 'K2 断')
                sub='许可 → 命令 → 动作确认 → 断预充'
                if index:
                    text='许可齐了，才发 K1 合闸命令'
                    sub='主路径动作确认后，再断 K2'
            elif source.endswith('energy.svg'):
                text='源供 152 J = 阻热 79.8 J + 容储 72.2 J'
                sub='到 95% · 理想无负载算例'
                if index:
                    text='I₀ ≈ 2.35 A     P₀ ≈ 941 W'
                    sub='还要查脉冲、重复发热与电压限制'
            elif source.endswith('evidence.svg'):
                text='命令 / 辅助机构 / 主路径 / 时间'
                sub='不同记录，各有证明范围'
                if index:
                    text='来源清楚 · 时间有效 · 相互印证'
                    sub='有记录，不等于已经取得许可'
            else:
                text=f'Ubus  {st["voltage"]:.1f} V     ΔU  {400-st["voltage"]:.1f} V'
                sub='400 V · 1 mF · 170 Ω · 教学示意'
                if index:
                    text='400 V    /    1 mF    /    170 Ω'
                    sub='教学算例；电压比例不授权合闸'
            d.text((320,27),text,font=common.font('bold',27),fill=BLUE)
            d.text((320,79),sub,font=common.font('text',24),fill=GOLD)
            img.paste(ribbon,(60,y))
    else:
        img.paste(left,(80,198))
        img.paste(right,(1540,198))
