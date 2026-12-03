"""Stage-four numbered inspection images; never edit source art or annotations.

Run with tmp/srt-whiteboard-animation/.venv/Scripts/python.exe.
Uses the pinned skill's previously reviewed preview-only adaptation.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'assets/whiteboard/reference-labs-02'
REVIEW=FOLDER/'review/regions'
SKILL=ROOT/'tmp/srt-whiteboard-animation'
PIN='696a7243c0e6ffb6827676e539c2ca5ebae2bf6b'
SCENES=(('scene-01-identifiability','参数可辨识性：冻结 → 输入 → 留出比较'),
        ('scene-02-opamp-limits','运放限制：扫频 → 改幅度 → 交叉核对'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mask_for(region):
    x,y,w,h=(region[k] for k in ('x','y','width','height'))
    assert all(type(v) is int for v in (x,y,w,h))
    assert min(x,y)>=0 and min(w,h)>0 and x+w<=1920 and y+h<=1080
    mask=np.zeros((1080,1920),dtype=bool)
    mask[y:y+h,x:x+w]=True
    return mask


def main():
    revision=subprocess.check_output(['git','-C',str(SKILL),'rev-parse','HEAD'],text=True).strip()
    assert revision==PIN
    REVIEW.mkdir(parents=True,exist_ok=True)
    preview_script=SKILL/'scripts/render_annotation_preview.py'
    # Reviewed extension of the first-batch presentation adaptation: fit badges
    # inside short regions, paint them above arrows, and cap sidebar spacing.
    # Pin the actual renderer, rather than accepting arbitrary local changes.
    assert digest(preview_script)=='21290e0a68022082ce20124ba3b351305c83189477a09bbb89e5959cd951c450'
    patch=subprocess.check_output(['git','-C',str(SKILL),'diff','--','scripts/render_annotation_preview.py'])
    baseline_patch=ROOT/'assets/whiteboard/reference-labs/review/render-annotation-preview.patch'
    assert digest(baseline_patch)=='a337ee79060e0da110a6333a66b9e0460a58aa9c94f408a63985c979b35ba62f'
    (REVIEW/'render-annotation-preview.patch').write_bytes(patch)
    (REVIEW/'upstream-LICENSE.txt').write_bytes((SKILL/'LICENSE').read_bytes())
    approved=json.loads((FOLDER/'annotation-validation.json').read_text(encoding='utf-8'))
    parsed=json.loads((FOLDER/'parsed-scenes.json').read_text(encoding='utf-8'))
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',26)
    sheet=Image.new('RGB',(1280,1180),'#F5EBD7')
    draw=ImageDraw.Draw(sheet)
    records=[]
    for scene_index,(name,title) in enumerate(SCENES):
        source=FOLDER/f'{name}.png'
        annotation=FOLDER/f'{name}.annotation.json'
        checked=next(s for s in approved['scenes'] if s['scene']==name)
        assert digest(source)==checked['source_sha256']
        assert digest(annotation)==checked['annotation_sha256']
        before={p.name:digest(p) for p in (source,annotation,FOLDER/f'{name}.svg')}
        cfg=json.loads(annotation.read_text(encoding='utf-8'))
        image=np.asarray(Image.open(source).convert('RGB'))
        assert image.shape==(1080,1920,3) and cfg['canvas']=={'width':1920,'height':1080}
        ink=np.any(image!=np.array([245,235,215]),axis=2)
        assert not ink[920:].any()
        elements=cfg['elements']
        union=np.zeros(ink.shape,dtype=bool)
        ownership=[]
        previous_end=0
        for seq,element in enumerate(elements,1):
            assert element['sequence']==seq
            reveal=element['reveal']
            start=reveal['startMs']
            end=start+reveal['durationMs']
            assert type(start) is int and type(end) is int and previous_end<=start<end
            cue=next(c for c in parsed['cues'] if c['text']==element['subtitle'])
            offset=scene_index*30000
            assert cue['startMs']-offset<=start<end<=cue['endMs']-offset
            rect=mask_for(element['region'])
            allowed=rect.copy()
            for later in elements[seq:]:
                allowed &= ~mask_for(later['region'])
            for protected in reveal['protectedRegions']:
                allowed &= ~mask_for(protected)
            owned=int(np.count_nonzero(allowed&ink))
            deferred=int(np.count_nonzero(rect&ink))-owned
            assert owned>0 and deferred==0
            assert not (union&allowed&ink).any()
            union |= allowed
            ownership.append({'sequence':seq,'label':element['label'],'start_ms':start,'end_ms':end,
                              'ink_pixels_owned':owned,'deferred_or_protected_ink_pixels':deferred})
            previous_end=end
        assert not (ink&~union).any()
        assert cfg['sceneDurationMs']==30000 and previous_end==29000
        preview=REVIEW/f'{name}-regions.png'
        subprocess.run([sys.executable,'-X','utf8',str(preview_script),str(source),str(annotation),str(preview)],check=True)
        with Image.open(preview) as pic:
            assert pic.size==(2560,1080)
            draw.text((24,scene_index*590+12),title,font=font,fill='#34383C')
            sheet.paste(pic.resize((1280,540),Image.Resampling.LANCZOS),(0,scene_index*590+50))
        assert all(digest(FOLDER/n)==h for n,h in before.items())
        records.append({'scene':name,'regions':len(elements),'source_and_annotation_unchanged':True,
                        'unassigned_ink_pixels':0,'ownership':ownership,'final_hold_ms':1000,
                        'sha256':{**before,preview.name:digest(preview)}})
    sheet.save(REVIEW/'region-contact-sheet.png')
    receipt={'stage':4,'skill_commit':PIN,'renderer_sha256':digest(preview_script),
             'renderer_patch_sha256':digest(REVIEW/'render-annotation-preview.patch'),
             'baseline_patch_sha256':digest(baseline_patch),
             'contact_sheet_sha256':digest(REVIEW/'region-contact-sheet.png'),
             'source_or_annotation_modified':False,'technical_checks':records,
             'semantic_review':'See README.md; numbered previews are not rendered animation quality approval.'}
    (REVIEW/'validation.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('PASS: 2 numbered region previews; 12 regions; unchanged sources; complete non-overlapping ink ownership; cue-aligned timing.')


if __name__=='__main__':
    main()
