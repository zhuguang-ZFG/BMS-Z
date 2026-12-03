"""Build m04's teaching diagrams from its fact ledger and the book's RC model.

This only authors SVG sources. capture/compose remain the video renderer.
Animation seconds are presentation time, never a contactor deadline.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import motion_style  # noqa: E402 -- repository script path

LEDGER = ROOT / "tools/video/microcourses/m04-precharge-gate.FACTS.json"
ASSETS = ROOT / "docs/circuits/assets"
PREFIX = "m04-precharge-"
DURATION = 10.0
W, H = 1000, 690
X0, X1, Y0, Y1, TMAX = 110, 900, 485, 180, 0.8

module_spec = importlib.util.spec_from_file_location(
    "precharge_book_model", ROOT / "bms-book/code/precharge_timeline.py")
assert module_spec and module_spec.loader
model = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(model)


def example() -> dict:
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    return ledger["teaching_model"]


def calculated() -> dict:
    p = example()
    u, r, c = p["pack_v"], p["resistance_ohm"], p["capacitance_f"]
    t95 = model.rise_time_s(0.95, r, c)
    return dict(tau=model.time_constant_s(r, c),
                t90=model.rise_time_s(0.90, r, c), t95=t95,
                current=model.surge_current_a(u, r), power=u*u/r,
                at_tau=model.bus_voltage_v(r*c, u, r, c),
                **model.energy_ledger_j(t95, u, r, c))


def xy(t: float, v: float) -> tuple[float, float]:
    return X0 + (X1-X0)*t/TMAX, Y0 - (Y0-Y1)*v/example()["pack_v"]


def curve_samples() -> list[tuple[float, float, float]]:
    p = example()
    return [(t, *xy(t, model.bus_voltage_v(
        t, p["pack_v"], p["resistance_ohm"], p["capacitance_f"])))
        for t in (TMAX*i/160 for i in range(161))]


def text(x, y, value, cls="label", **attrs) -> str:
    extra = " ".join(f'{key.replace("_", "-")}="{escape(str(val), quote=True)}"'
                     for key, val in attrs.items())
    return f'<text x="{x}" y="{y}" class="{cls}" {extra}>{escape(str(value))}</text>'


def animation(attr, values, times, *, mode="discrete", duration=DURATION) -> str:
    ease = ' data-ease="linear"' if mode == "linear" else ""
    return (f'<animate attributeName="{attr}" values="{values}" keyTimes="{times}" '
            f'calcMode="{mode}" dur="{duration:g}s" repeatCount="1" fill="freeze"{ease}/>')


def visible(content: str, start=0.0, end=1.0, id="") -> str:
    # Base opacity is the last readable state when SMIL is unsupported.
    values, times = [int(start == 0)], [0.0]
    if start:
        values.append(1)
        times.append(start)
    if end < 1:
        values.append(0)
        times.append(end)
    values.append(int(end == 1))
    times.append(1.0)
    return (f'<g id="{id}" opacity="{int(end == 1)}">' +
            animation("opacity", ";".join(map(str, values)), ";".join(map(str, times))) +
            content + "</g>")


def writing(value: str, *, x=135, y=608, width=710) -> str:
    """A branded pen reveals one handwritten annotation; it cannot cover the plot."""
    return f'''<defs><clipPath id="note-reveal"><rect x="{x-5}" y="{y-44}" width="{width}" height="65">
      {animation('width', f'0;0;{width};{width}', '0;.64;.88;1', mode='linear')}
      </rect></clipPath></defs>
      <g clip-path="url(#note-reveal)">{text(x,y,value,'hand')}
        <path class="gold-line" d="M{x} {y+12} Q{x+width/2} {y+5} {x+width} {y+12}"/></g>
      <g class="pen motion-only" opacity="0">
        {animation('opacity','0;1;0;0','0;.64;.88;1')}
        <animateTransform attributeName="transform" type="translate" values="{x} {y};{x} {y};{x+width} {y};{x+width} {y}"
          keyTimes="0;.64;.88;1" dur="10s" repeatCount="1" fill="freeze" calcMode="linear" data-ease="linear"/>
        <path d="M0 0 L12 -12 L108 -12 Q116 -6 108 0 L12 0 Z" fill="#176b73" stroke="#293b3a" stroke-width="1.5"/>
        <path d="M0 0 L12 -12 L12 0 Z" fill="#e5b064"/>
        <text x="20" y="-3" font-size="12" fill="#fffdf5">小电讲电路</text>
      </g>'''


def static_copy(body: str) -> str:
    """A readable last state for reduced motion/print, with independent clip IDs."""
    root = ET.fromstring('<g>' + body + '</g>')
    for parent in root.iter():
        for child in list(parent):
            if child.tag.startswith('animate'):
                parent.remove(child)
    ids = {el.get('id') for el in root.iter() if el.get('id')}
    for el in root.iter():
        if el.get('id'):
            el.set('id', 'still-' + el.get('id'))
        for key,value in list(el.attrib.items()):
            for ref in ids:
                value=value.replace(f'url(#{ref})', f'url(#still-{ref})')
            el.set(key,value)
    return ET.tostring(root,encoding='unicode')


def shell(title: str, desc: str, body: str) -> str:
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 800 552"
 role="img" aria-labelledby="title description" data-duration="10" data-facts="m04-precharge-gate.FACTS.json">
 <title id="title">{escape(title)}</title><desc id="description">{escape(desc)}</desc>
 <style>
 svg{{font-family:"Microsoft YaHei","Noto Sans SC",sans-serif}}
 .paper{{fill:#fffdf5}} .ink,.label,.title,.big,.small,.hand{{fill:#293b3a}}
 .label{{font-size:25px}} .title{{font-size:33px;font-weight:700}} .big{{font-size:44px;font-weight:700}}
 .small{{font-size:20px;fill:#626d65}} .hand{{font-family:KaiTi,"Microsoft YaHei",sans-serif;font-size:32px;font-weight:700}}
 .muted{{fill:#626d65}} .blue{{fill:#176b73}} .ochre{{fill:#926717}} .red{{fill:#b84745}}
 .wire,.curve,.gold-line,.axis,.ghost{{fill:none;stroke-linecap:round;stroke-linejoin:round}}
 .wire{{stroke:#425756;stroke-width:4}} .curve{{stroke:#176b73;stroke-width:5}}
 .gold-line{{stroke:#b88420;stroke-width:4}} .axis{{stroke:#83908b;stroke-width:1.5}}
 .ghost{{stroke:#a6b5af;stroke-width:3;stroke-dasharray:9 8}}
 .wash{{fill:#f7f2e5}} .marker{{fill:#fbefc7}} .node{{fill:#fffdf5;stroke:#425756;stroke-width:3}}
 .pen,.motion-only{{pointer-events:none}} .static-only{{display:none}}
 /* Keep the approved paper drawing in dark readers, with a dimmer paper tone. */
 @media (prefers-color-scheme: dark){{
   .paper{{fill:#f1eadb}} .node{{fill:#f1eadb}}
   .small{{fill:#54655d}} .axis{{stroke:#788881}}
 }}
 @media(prefers-reduced-motion:reduce),print{{.live-scene,.animated-scene,.motion-only{{display:none}} .static-only{{display:inline}}}}
 </style>
 <g transform="scale(.8)"><rect class="paper" width="1000" height="690" rx="20"/>
 <path d="M30 86 Q520 80 970 86" stroke="#d7ccb8" fill="none"/>
 {text(34,55,title,'title')}{text(966,55,'小电讲电路','small',text_anchor='end')}
 <g class="live-scene">{body}</g><g class="static-only">{static_copy(body)}</g>
 {text(35,666,'教学示意 · 400 V / 1 mF / 170 Ω · 不是产品阈值','small')}</g>
 </svg>\n'''


def curve_chart(*, fault=False) -> str:
    samples = curve_samples()
    points = " ".join(f'{x:.2f},{y:.2f}' for _, x, y in samples)
    out = text(35,148,'母线 / V','small')
    for v in (0, 200, 400):
        _, y = xy(0, v)
        out += f'<path class="axis" opacity=".35" d="M{X0} {y} H{X1}"/>'
        out += text(92,y+7,v,'small',text_anchor='end')
    out += f'<path class="axis" d="M{X0} {Y1-15} V{Y0} H{X1+25}"/>'
    for t in (0, .17, .391, .509, .8):
        x, _ = xy(t, 0)
        out += f'<path class="axis" d="M{x:.2f} {Y0} v8"/>'
        out += text(round(x,2),Y0+34,f'{t:g}','small',text_anchor='middle')
    out += text(927,Y0+34,'t / s','small')
    out += f'<polyline id="normal-curve" class="{"ghost" if fault else "curve"}" points="{points}"/>'
    if not fault:
        # Reveal along x, not path length: one presentation increment is one physical time increment.
        out = (f'<defs><clipPath id="curve-window"><rect x="{X0}" y="160" width="{X1-X0}" height="340">' +
               animation('width',f'0;0;{X1-X0};{X1-X0}','0;.08;.60;1',mode='linear') +
               '</rect></clipPath></defs>' + out.replace('id="normal-curve"', 'id="normal-curve" clip-path="url(#curve-window)"'))
        calc = calculated()
        for when, voltage, label, xlab, ylab in (
            (calc['tau'], calc['at_tau'], '0.17 s → 253 V', 140, 260),
            (calc['t95'], 380, '0.509 s → 380 V', 570, 150),
        ):
            x,y=xy(when,voltage)
            callout = f'<path class="ghost" d="M{x:.2f} {Y0} V{y:.2f}"/>'
            callout += f'<circle class="paper" stroke="#176b73" stroke-width="4" cx="{x:.2f}" cy="{y:.2f}" r="7"/>'
            callout += text(xlab,ylab,label,'label blue')
            out += visible(callout,.08+.52*when/TMAX)
    else:
        # Deliberately schematic observations, not a new RC fit or a diagnosis.
        plateau=example()['abnormal_plateau_v']
        observations=[(t,plateau*f) for t,f in [(0,0),(.045,.4),(.10,.775),(.17,.95),(.30,1),(.50,1),(.65,1),(.80,1)]]
        coords=' '.join(f'{xy(t,v)[0]:.2f},{xy(t,v)[1]:.2f}' for t,v in observations)
        out += f'<polyline id="observed-curve" class="gold-line" points="{coords}"/>'
        out += text(680,435,f'约 {plateau:g} V · 停住','label ochre')
        out += text(670,245,'理想 RC 对照','small')
        # One nonrepeating cursor, deliberately without assigning a timeout instant.
        out += visible(f'<circle cx="{xy(.8,plateau)[0]}" cy="{xy(.8,plateau)[1]}" r="9" fill="#b88420"/>',.25)
    return out


def curve_scene() -> str:
    body=text(35,115,'理想恒压源 · 空电容 · 无并联负载','small')+curve_chart()
    body+=writing('380 V 仍差 20 V，K1 保持打开')
    return shell('电压到了九成五，主闸先别动',
                 '精确 RC 曲线，0.17 秒约 253 伏，0.509 秒到 380 伏。比例不授权合闸，K1 始终打开。',body)


def fault_scene(*, question=False) -> str:
    body=text(35,115,'异常曲线为示意；超时限值由设计给定，图中不标超时秒数','small')+curve_chart(fault=True)
    title='命令发了，母线怎么不往上走？' if question else '已超时且未达条件：禁止合 K1'
    note='再等几秒，就能合主闸吗？' if question else '先禁止合闸，故障位置另查'
    body+=writing(note)
    return shell(title,'40 伏为异常教学观测，不是阈值；不能从曲线形状确定根因。主闸未获合闸许可。',body)


# Normal-success sequence is conditional, not a simulation of mechanical delays.
# Each tuple: start fraction, complete permit, K1 command, K1 observed, K2 observed.
PERMIT_STATES = [
    (0.0, False, False, False, True),
    (.30, True, False, False, True),
    (.46, True, True, False, True),
    (.64, True, True, True, True),
    (.82, True, True, True, False),
]


def circuit() -> str:
    out='''<path class="wire" d="M130 240 H360 M460 240 H850 V350 M850 380 V480 H130 V365 M130 335 V240
      M240 240 V165 H350 M450 165 H530 M650 165 H730 V240"/>
    <path class="wire" d="M105 335 H155 M116 365 H144 M825 350 H875 M825 380 H875"/>
    <path class="gold-line" d="M530 165 l10 -13 18 26 18 -26 18 26 18 -26 18 26 20 -13"/>
    <circle class="node" cx="360" cy="240" r="6"/><circle class="node" cx="460" cy="240" r="6"/>
    <circle class="node" cx="350" cy="165" r="6"/><circle class="node" cx="450" cy="165" r="6"/>
    <g id="k1-contact"><path class="curve" d="M360 240 H460"/></g>
    <g id="k2-contact"><path class="curve" d="M350 165 L437 130"/></g>'''
    out=out.replace('<g id="k1-contact">','<g id="k1-contact">'+
        '<animateTransform attributeName="transform" type="rotate" values="-23 360 240;-23 360 240;0 360 240;0 360 240" keyTimes="0;.46;.64;1" dur="10s" calcMode="discrete" repeatCount="1" fill="freeze"/>')
    # The K2 base path is open; during precharge/transfer render a horizontal contact.
    out=out.replace('<g id="k2-contact">','<g id="k2-contact">'+animation('opacity','0;0;1;1','0;.64;.82;1'))
    out+=visible('<path id="k2-closed" class="curve" d="M350 165 H450"/>',0,.82)
    out+=text(30,350,'400 V','label')+text(630,370,'Cdc = 1 mF','label')
    out+=text(520,128,'Rpre = 170 Ω','label ochre')+text(370,128,'K2','label blue')
    out+=text(390,292,'K1 主闸','label blue')
    out+=text(245,457,'负极回路已接通，图中省略负极接触器','small')
    return out


def permit_scene() -> str:
    body=text(35,115,'顺序示意 · 不代表动作时限','small')
    labels=[('许可待核对','K1 命令：未发 / 主触点：未确认'),
            ('全部许可成立','含压差、有效测量、过程、保护与器件限制'),
            ('发出 K1 合闸命令','主路径动作仍待确认；K2 保持闭合'),
            ('主路径动作已确认','辅助反馈与有效电压、电流、时序交叉核对'),
            ('再断 K2，核对反馈','交接完成；K1 承载主路径')]
    body+='<g class="animated-scene">'+circuit()
    for i,(start,_permit,_command,_observed,_k2) in enumerate(PERMIT_STATES):
        end=PERMIT_STATES[i+1][0] if i+1<len(PERMIT_STATES) else 1
        group=text(500,545,labels[i][0],'big blue',text_anchor='middle')
        group+=text(500,590,labels[i][1],'label',text_anchor='middle')
        body+=visible(group,start,end,id=f'phase-{i}')
    body+='</g>'
    body+='<g class="static-only">'+text(65,210,'合 K2 → 核对全部许可 → 发 K1 命令','label')
    body+=text(65,290,'→ 主路径动作确认 → 断 K2 并核对反馈','label')
    body+=text(65,390,'命令、辅助触点与主路径观测分别留证据','label')+'</g>'
    return shell('合闸许可和动作确认，分开两拍',
                 '负极已接通的简化回路。全部许可先成立，再发 K1 命令，独立证据确认动作后才断 K2。',body)


def evidence_scene() -> str:
    body=text(35,115,'放在同一份记录里看；四行信息各有证明范围','small')
    rows=[('01','线圈命令','请求发出了，尚未证明动作'),
          ('02','辅助触点','辅助机构状态，尚未证明主路径'),
          ('03','电压 / 电流','主路径观测，还要核对采样有效性'),
          ('04','来源 / 时间','谁采的、何时采的、是否仍然有效')]
    for i,(n,a,b) in enumerate(rows):
        y=180+95*i
        body+=f'<path class="axis" opacity=".4" d="M50 {y+62} H950"/>'
        body+=text(50,y+28,n,'big ochre')+text(145,y+25,a,'label blue')
        body+=text(405,y+25,b,'label')
        body+=visible(f'<path class="gold-line" d="M140 {y+43} H345"/>',i*.14,.14*(i+1) if i<3 else 1)
    body+=writing('证据要相互核对，不能只数有没有')
    return shell('“已发送”，只走完了第一行',
                 '命令、辅助反馈、电压电流与时间证据的证明对象不同。未给出虚构的故障日志或通过结果。',body)


def energy_scene() -> str:
    c=calculated()
    body=text(35,115,'同一个理想无负载算例；主闸尚未闭合','small')
    body+=text(55,185,f'I₀ = 400 / 170 ≈ {c["current"]:.2f} A','label blue')
    body+=text(550,185,f'P₀ ≈ {c["power"]:.0f} W（刚接通）','label ochre')
    for title,source,heat,stored,y in [('到 95%',c['source_j'],c['resistor_j'],c['capacitor_j'],280),
                                       ('理想稳态',160,80,80,425)]:
        body+=text(55,y,title,'label')
        body+=text(55,y+48,f'源供 {source:g} J','label blue')
        body+=f'<rect class="marker" x="290" y="{y-25}" width="{heat*3.5:g}" height="56" rx="4"/>'
        body+=f'<rect x="{290+heat*3.5:g}" y="{y-25}" width="{stored*3.5:g}" height="56" fill="#d9e9e2" rx="4"/>'
        body+=text(305,y+12,f'阻热 {heat:g} J','label ochre')
        body+=text(310+heat*3.5,y+12,f'容储 {stored:g} J','label blue')
        body+=text(290,y+65,f'{source:g} = {heat:g} + {stored:g} J','label')
    body+=writing('两份能量分开记；选型还要查脉冲')
    return shell('这笔能量，分别去了哪里？',
                 '95% 时源供152焦等于阻热79.8焦加容储72.2焦。理想稳态160等于80加80焦。',body)


def sources() -> dict[str,str]:
    diagrams = {PREFIX+'question.svg':fault_scene(question=True),
                PREFIX+'curve.svg':curve_scene(), PREFIX+'permit.svg':permit_scene(),
                PREFIX+'evidence.svg':evidence_scene(), PREFIX+'energy.svg':energy_scene(),
                PREFIX+'timeout.svg':fault_scene()}
    return {name: motion_style.decorate(svg) for name, svg in diagrams.items()}


def main() -> None:
    for name,svg in sources().items():
        (ASSETS/name).write_text(svg,encoding='utf-8',newline='\n')
        print(name)


if __name__=='__main__':
    main()
