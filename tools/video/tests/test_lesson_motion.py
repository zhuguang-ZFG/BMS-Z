import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import lesson_motion as motion

SOURCE=Path(__file__).resolve().parents[1]/'lessons/I-C00-L01-current-loop.json'


def beat(bid):
    source=json.loads(SOURCE.read_text(encoding='utf-8'))
    b=next(b for s in source['segments'] for b in s['beats'] if b['id']==bid)
    return {'lesson':b,'vo':b['vo'],'vo_dur':20,'dur':20.3,'start':0,
        'effect_cues':[{**e,'second':1+i*3} for i,e in enumerate(motion.effects(b))]}


def test_all_director_phrases_exist_once_in_approved_narration():
    source=json.loads(SOURCE.read_text(encoding='utf-8'))
    for s in source['segments']:
        for b in s['beats']:
            motion.effects(b)


def test_opening_never_leaks_current_answers_and_reveal_follows_speech():
    for i in range(1,8):
        assert motion.state(beat(f'b{i:02d}'),15)['readings']==[None]*3
    b=beat('b08')
    assert motion.state(b,.5)['readings']==[None]*3
    assert motion.state(b,2)['readings']==[1,None,None]
    assert motion.state(b,5)['readings']==[1,1,None]
    assert motion.state(b,8)['readings']==[1,1,1]


def test_swap_moves_identity_and_never_discloses_prediction_answer():
    b=beat('b20')
    assert motion.state(b,0)['identities']==['R1','R2']
    s=motion.state(b,5)
    assert s['identities']==['R2','R1'] and s['model']['node_voltages_v'][1]==1
    assert s['readings']==[None]*3 and not s['moving']


def test_parameter_changes_affect_the_whole_loop_at_once():
    b=beat('b22')
    assert motion.state(b,0)['readings']==[1]*3
    assert motion.state(b,5)['readings']==[.5]*3
    assert motion.state(b,5)['model']['drops_v']==[1,4]
    s=motion.state(beat('b23'),5)
    assert s['readings']==[0]*3 and not s['moving']
    assert s['model']['switch_voltage_v']==5


def test_exercise_hold_has_no_decorative_motion():
    s=motion.state(beat('b25'),25)
    assert not s['moving'] and s['readings']==[None]*3


@pytest.mark.parametrize('value',['V1=5 V','S1','R1=1 kΩ','R2=4 kΩ','1 mA = 1 mC/s','I = 5 V ÷ 5 kΩ','R1: 1 V'])
def test_technical_handwriting_has_real_stroke_paths(value):
    assert motion.lettering(value,(30,90))


@pytest.mark.parametrize('value',['U=IR','5V→4V','VB=?'])
def test_voltage_lesson_handwriting_glyphs_have_real_stroke_paths(value):
    assert motion.lettering(value,(30,90))


@pytest.mark.parametrize('bid',['b01','b03','b12','b16'])
def test_close_narration_cues_never_create_two_simultaneous_pens(monkeypatch,bid):
    b=beat(bid)
    for i,event in enumerate(b['effect_cues']):
        event['second']=1+i*.6
    calls=[]
    monkeypatch.setattr(motion,'draw_pen',lambda *args:calls.append(1))
    for t in [i/30 for i in range(180)]:
        calls.clear()
        motion.base_circuit(b,t)
        motion.notes(b,t,600,600)
        assert len(calls)<=1,(bid,t)


@pytest.mark.parametrize('bid',['b09','b26'])
def test_portrait_explanations_do_not_overlap_readouts_or_equations(monkeypatch,bid):
    import common
    boxes=[]
    original_text=motion.txt
    original_write=motion.write
    def collect_text(draw,xy,value,size=32,color=motion.ink.INK,anchor=None,bold=False):
        boxes.append((str(value),draw.textbbox(xy,str(value),
            font=common.font('bold' if bold else 'text',size),anchor=anchor)))
        return original_text(draw,xy,value,size,color,anchor,bold)
    def collect_write(img,value,xy,p,size=33):
        if p>0:
            points=[pt for stroke,_,_ in motion.lettering(value,xy,size) for pt in stroke]
            boxes.append((value,(min(x for x,y in points)-2,min(y for x,y in points)-2,
                                 max(x for x,y in points)+2,max(y for x,y in points)+2)))
        return original_write(img,value,xy,p,size)
    monkeypatch.setattr(motion,'txt',collect_text)
    monkeypatch.setattr(motion,'write',collect_write)
    motion.notes(beat(bid),19,920,392)
    for i,(label,a) in enumerate(boxes):
        for other,b in boxes[i+1:]:
            overlap_x=min(a[2],b[2])-max(a[0],b[0])
            overlap_y=min(a[3],b[3])-max(a[1],b[1])
            assert overlap_x<=2 or overlap_y<=2,(label,other)
