"""Stage-five region plan; write candidates to --output-dir before editor save."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'assets/whiteboard/reference-labs'


def rectangle(x, y, width, height):
    return dict(x=x, y=y, width=width, height=height)


def build(output_dir=SOURCE):
    parsed = json.loads((SOURCE / 'parsed-scenes.json').read_text(encoding='utf-8'))
    cues = parsed['cues']
    scenes = [
        ('scene-01-probe', [
            ('原信号与源阻抗', '先完整显示信号来源和源阻抗', 1, rectangle(95,310,480,180), 300,5400),
            ('探头接入与节点变化', '探头成为负载，节点变化连接线属于本区', 2, rectangle(575,180,565,510), 6000,5700),
            ('示波器与显示连接', '完整显示仪器和显示层连接线，不等同于未加载信号', 3, rectangle(1140,225,545,465), 12000,5700),
            ('补偿调节', '只调整显示关系，不消除加载', 4, rectangle(1515,700,170,170), 18000,5700),
            ('加载与显示分别核对', '下方三组波形对照，不截取上方仪器主体', 5, rectangle(115,700,1290,170), 24000,5000),
        ]),
        ('scene-02-sop', [
            ('电芯与电流请求', '完整显示电芯和请求引线，后续区域不截取电芯', 6, rectangle(110,385,400,360), 300,5400),
            ('电量约束', '第一条允许条件', 7, rectangle(535,215,235,255), 6000,1700),
            ('电压约束', '第二条允许条件，不能与电量相加', 7, rectangle(905,215,235,255), 7900,1700),
            ('温度约束', '第三条允许条件，温度界为模型上界', 7, rectangle(1275,215,235,255), 9800,1900),
            ('历史负载留下的极化', '极化尾单独呈现，不覆盖电芯与请求引线', 8, rectangle(145,805,335,140), 12000,2200),
            ('误差与余量变化', '完整显示三个误差提示及向下箭头，建立约束入口', 8, rectangle(535,470,995,160), 14400,3300),
            ('同一请求通过全部条件', '接续上方约束入口，画出共同通路与约束下沿', 9, rectangle(510,630,1120,180), 18000,5700),
            ('有限场景下的放行', '只表示该教学场景通过，不代表产品认证', 10, rectangle(1630,610,160,190), 24000,5000),
        ]),
        ('scene-03-precharge', [
            ('电池与完整预充回路', '完整显示主回路和限流支路，开关符号只表示结构', 11, rectangle(105,115,1515,485), 300,5400),
            ('许可后的合闸命令', '先显示命令箭头与受控对象，尚不显示返回反馈', 12, rectangle(600,690,725,200), 6000,5700),
            ('命令之后的独立反馈', '呈现橙色返回箭头及连接端点，明确晚于命令', 13, rectangle(810,832,330,35), 12000,5700),
            ('反馈确认后的重叠计时', '时钟晚于独立反馈出现，再进入预充撤销阶段', 14, rectangle(1370,710,165,170), 18000,5700),
            ('两次确认分别完成', '主闭合和预充断开分别确认，异常仍需中止', 15, rectangle(1585,710,105,205), 24000,5000),
        ]),
    ]
    output_dir.mkdir(parents=True, exist_ok=True)
    for scene_index, (name, entries) in enumerate(scenes):
        elements = []
        for i, (label, role, cue, region, start, duration) in enumerate(entries, 1):
            x,y,w,h = (region[k] for k in ('x','y','width','height'))
            assert min(x,y)>=0 and x+w<=1920 and y+h<=1080
            assert start+duration<=29500
            if elements:
                prev=elements[-1]['reveal']
                assert start>=prev['startMs']+prev['durationMs']
            elements.append(dict(id=f'part-{i:02}', label=label, sequence=i, narrativeRole=role,
                subtitle=cues[cue-1]['text'], type='structure', region=region,
                reveal=dict(direction='left_to_right',startMs=start,durationMs=duration,
                            maskPaddingPx=0,protectedRegions=[]),
                handPath=dict(start=[x+w/2,y+h/2],end=[x+w,y+h/2],easing='easeInOut')))
        data=dict(sceneId=name,canvas=dict(width=1920,height=1080),
                  storyBasis=parsed['scenes'][scene_index]['text'],sceneDurationMs=30000,elements=elements)
        (output_dir/f'{name}.annotation.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8', newline='\n')
    print('Three scene plans: 5/8/5 regions, serial timing, 30s per scene, 1s final hold.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=SOURCE)
    build(parser.parse_args().output_dir)
