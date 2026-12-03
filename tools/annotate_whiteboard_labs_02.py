"""Stage-three semantic annotation for the visually reviewed second batch."""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'assets/whiteboard/reference-labs-02'


def main():
    parsed=json.loads((FOLDER/'parsed-scenes.json').read_text(encoding='utf-8'))
    approved=json.loads((FOLDER/'lineart-validation.json').read_text(encoding='utf-8'))
    plans=[('scene-01-identifiability',[
        ('短脉冲与近似重合的预测','先呈现合成短窗观测和两组接近的预测，不把噪声画成模型完全相同',1,(100,110,520,440),300,5400),
        ('两组不同的 RC 候选','同样的电容与不同的电阻是预先选定候选，不是两个拟合最优解',2,(745,165,330,450),6000,5700),
        ('冻结候选参数','先封存参数，尚未显示留出预测结果',3,(770,630,280,155),12000,1700),
        ('从冻结参数走向预测','用箭头承接已冻结候选，禁止从验证结果回流调参',3,(1075,325,140,45),13900,1100),
        ('独立长脉冲输入','冻结后引出预留输入，和左侧短窗采用不同时间尺度',3,(1225,110,555,100),15200,2500),
        ('留出数据与分开的预测','只在此时展开留出结果，不重新估计参数、初态或基线',4,(1240,250,550,300),18000,5700),
        ('另留最终验证数据','如果据此修改模型，需要一批新的最终验证数据，封存图形不代表通过',5,(1430,645,325,230),24000,5000),
    ]),('scene-02-opamp-limits',[
        ('小信号扫频','先看同幅小信号的频率变化、增益和相位，不提前显示大幅失真',6,(110,70,500,490),300,5400),
        ('同频增大幅度与斜率受限','竖向箭头表示幅度增加，波形来自单极点加压摆限制模型',7,(635,60,600,520),6000,5700),
        ('同频减小幅度','幅度降低后恢复近似正弦，支持压摆率受限的解释',8,(1245,60,600,410),12000,5700),
        ('单独检查削顶与边界','虚线框是实物排查示意，不能当作此模型模拟结果',9,(110,645,530,250),18000,5700),
        ('斜率幅度与器件条件交叉核对','形状只是线索，还需测斜率并核对供电、负载、输入和输出边界',10,(830,675,840,200),24000,5000),
    ])]
    records=[]
    pending=[]
    for scene_index,(name,entries) in enumerate(plans):
        source=FOLDER/f'{name}.png'
        checked=next(r for r in approved['scenes'] if r['scene']==name)
        for ext in ('svg','png'):
            assert hashlib.sha256((FOLDER/f'{name}.{ext}').read_bytes()).hexdigest()==checked['sha256'][ext]
        pixels=np.asarray(Image.open(source).convert('RGB'))
        assert pixels.shape==(1080,1920,3)
        ink=np.any(pixels!=np.array([245,235,215]),axis=2)
        coverage=np.zeros(ink.shape,dtype=np.uint8)
        elements=[]
        for sequence,(label,role,cue,box,start,duration) in enumerate(entries,1):
            x,y,w,h=box
            assert all(isinstance(v,int) for v in box)
            assert min(x,y)>=0 and x+w<=1920 and y+h<=920
            region=dict(x=x,y=y,width=w,height=h)
            coverage[y:y+h,x:x+w]+=1
            if elements:
                last=elements[-1]['reveal']
                assert start>=last['startMs']+last['durationMs']
            subtitle=parsed['cues'][cue-1]
            offset=scene_index*30000
            assert subtitle['startMs']-offset<=start<start+duration<=subtitle['endMs']-offset
            elements.append(dict(id=f'part-{sequence:02}',label=label,sequence=sequence,
                narrativeRole=role,subtitle=subtitle['text'],type='structure',region=region,
                reveal=dict(direction='left_to_right',startMs=start,durationMs=duration,
                            maskPaddingPx=0,protectedRegions=[]),
                handPath=dict(start=[x,y+h//2],end=[x+w,y+h//2],easing='easeInOut')))
        missing=int(np.count_nonzero(ink & (coverage==0)))
        overlap=int(np.count_nonzero(ink & (coverage>1)))
        assert missing==0,(name,'unassigned ink',missing)
        assert overlap==0,(name,'overlapping ink',overlap)
        end=elements[-1]['reveal']['startMs']+elements[-1]['reveal']['durationMs']
        assert end==29000
        cfg=dict(sceneId=name,canvas=dict(width=1920,height=1080),
                 storyBasis=parsed['scenes'][scene_index]['text'],sceneDurationMs=30000,elements=elements)
        path=FOLDER/f'{name}.annotation.json'
        text=json.dumps(cfg,ensure_ascii=False,indent=2)+'\n'
        pending.append((path,text))
        records.append(dict(scene=name,regions=len(elements),source_sha256=checked['sha256']['png'],
            annotation_sha256=hashlib.sha256(text.encode()).hexdigest(),ink_pixels=int(ink.sum()),
            uncovered_ink_pixels=missing,overlapping_ink_pixels=overlap,final_hold_ms=1000))
    # All validation succeeds before writing the pair. Immediately open the
    # upstream editor with the companion helper after running this command.
    for path,text in pending:
        path.write_text(text,encoding='utf-8',newline='\n')
    (FOLDER/'annotation-validation.json').write_text(json.dumps({'stage':3,'scenes':records},ensure_ascii=False,indent=2)+'\n',encoding='utf-8', newline='\n')
    print('PASS: 7 + 5 regions; all ink assigned once; serial cue-aligned timing; 1s final hold.')


if __name__=='__main__':
    main()
