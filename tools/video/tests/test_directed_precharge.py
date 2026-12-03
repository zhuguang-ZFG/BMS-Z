import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def test_camera_never_crops_the_plot_outside_its_canvas():
    import precharge_director as fx
    for subject in ('question', 'curve', 'permit', 'energy', 'evidence', 'timeout'):
        for t in np.linspace(0, 12, 100):
            x, y, w, h = fx.camera_box(subject, float(t), 1000, 600)
            assert 0 <= x <= 1000-w
            assert 0 <= y <= 600-h
            assert w > 700 and h > 400
            if subject in {'question','curve','timeout'}:
                assert x <= 89 and x+w >= 925
                assert y <= 55 and y+h >= 555


def test_paper_chapter_transition_spreads_luminance_over_more_frames():
    import compose
    tl={'motion_profile':'precharge-directed','beats':[
        {'seg_title':'one','start':0.},{'seg_title':'two','start':3.}]}
    dips=compose._segment_dip(tl)
    brightness=np.array([dips.get(i,1.)*150 for i in range(76,105)])
    assert np.max(np.abs(np.diff(brightness))) < 25


def test_directed_sequence_does_not_equate_command_with_confirmation():
    import precharge_director as fx
    s = fx.scene_state('permit', 5)
    assert s['command'] and not s['k1'] and s['k2']
    assert fx.scene_state('permit', 7)['k1']
    assert not fx.scene_state('permit', 9)['k2']


def test_circuit_is_constructed_by_the_pen_before_future_wires_appear(monkeypatch):
    from PIL import Image
    import precharge_director as fx
    beat = {'pen_drawing': {'mode': 'construct', 'start': .4, 'duration': 10.4}}
    tips = []
    monkeypatch.setattr(fx, 'pen', lambda img, x, y: tips.append((x, y)))
    early = Image.new('RGB', (1000, 600), fx.PAPER)
    fx.circuit(early, beat, 1., 0., risk=True)
    paper = Image.new('RGB', (1, 1), fx.PAPER).getpixel((0, 0))
    assert early.getpixel((860, 380)) == paper, 'return wire must wait for its stroke'
    assert len(tips) == 1, 'the drawing must have one visible pen'
    for t in (3., 5., 8., 10.):
        tips.clear()
        frame = Image.new('RGB', (1000, 600), fx.PAPER)
        fx.circuit(frame, beat, t, 0., risk=True)
        assert len(tips) == 1, f'pen vanished during construction at {t}'
    tips.clear()
    final = Image.new('RGB', (1000, 600), fx.PAPER)
    fx.circuit(final, beat, 11., 0., risk=True)
    assert final.getpixel((860, 380)) != paper
    assert final.getpixel((860, 318)) == paper, 'never bridge capacitor plates'
    assert not tips, 'pen should leave the finished circuit readable'


def test_pen_tracks_the_last_ink_and_lifts_without_connecting_strokes():
    from PIL import Image
    import precharge_director as fx
    strokes=((((10,60),(110,60)),fx.BLUE,3),(((210,60),(310,60)),fx.BLUE,3))
    img=Image.new('RGB',(340,100),fx.PAPER)
    tip=fx.trace_strokes(img,strokes,50/220)
    assert tip == pytest.approx((60,60))
    assert img.getpixel((60,60)) != img.getpixel((70,60))
    img=Image.new('RGB',(340,100),fx.PAPER)
    tip=fx.trace_strokes(img,strokes,.5)
    assert tip == pytest.approx((160,50))
    assert img.getpixel((160,60)) == Image.new('RGB',(1,1),fx.PAPER).getpixel((0,0))


def test_handwritten_parameters_fit_the_board_and_finish_before_the_cut():
    import precharge_director as fx
    for points,_,_ in fx.circuit_strokes(False,True):
        assert all(75<=x<=900 and 30<=y<=460 for x,y in points)
    beat={'pen_drawing':{'mode':'curve-follow'},'dur':18.6657,
          'effect_cues':[{'name':'difference','second':17.696021}]}
    assert 0<fx.writing_progress(beat,'difference',17.7,2.7,8)<1
    assert fx.writing_progress(beat,'difference',18.32,2.7,8)==1


def test_energy_bars_share_one_model_and_scale():
    import precharge_director as fx
    rows = fx.energy_rows()
    assert rows[0] == pytest.approx((152, 79.8, 72.2))
    assert rows[1] == pytest.approx((160, 80, 80))
    for source, heat, stored in rows:
        assert source == pytest.approx(heat+stored)


def test_curve_holds_the_narrated_95_percent_snapshot_for_the_20_volt_explanation():
    import precharge_director as fx
    for source_t in (5.,6.,9.9):
        state=fx.scene_state('curve',source_t)
        assert state['voltage'] == pytest.approx(380.)
        assert 400-state['voltage'] == pytest.approx(20.)
        assert state['time'] == pytest.approx(fx.visuals.calculated()['t95'])
        assert state['current'] == pytest.approx(20/170)
    assert fx.scene_state('curve',2.)['voltage'] < 380


def test_pen_leaves_the_curve_when_the_explanation_holds(monkeypatch):
    from PIL import Image
    import precharge_director as fx
    tips=[]
    monkeypatch.setattr(fx,'pen',lambda img,x,y:tips.append((x,y)))
    beat={'pen_drawing':{'mode':'curve-follow'},'dur':20.,'effect_cues':[]}
    fx.curve(Image.new('RGB',(1000,600),fx.PAPER),'curve',beat,19.,9.9)
    assert not tips


def test_voltage_handwriting_lift_keeps_the_whole_pen_inside_zoom(monkeypatch):
    from PIL import Image
    import precharge_director as fx
    tips=[]
    monkeypatch.setattr(fx, 'pen', lambda img,x,y: tips.append((x,y)))
    beat={'pen_drawing':{'mode':'curve-follow'}, 'dur':20.,
          'effect_cues':[{'name':'voltage','second':3.}, {'name':'difference','second':10.}]}
    x0,y0,w,h=fx.camera_box('curve',5.4,1000,600)
    for t in np.linspace(3.01,4.69,100):
        tips.clear()
        fx.curve(Image.new('RGB',(1000,600),fx.PAPER),'curve',beat,float(t),5.4)
        for x,y in tips:
            left=x>730
            box=fx.pen_asset(.9,left).getbbox()
            px,py=round(x-(228 if left else 2)*.9),round(y-57*.9)
            assert x0<=px+box[0] and px+box[2]<=x0+w
            assert y0<=py+box[1] and py+box[3]<=y0+h


def test_directed_mix_checks_timeline_events_without_needing_silent_gaps():
    import assemble
    tl={'sound_design':'warm-notebook-v1','beats':[
        {'seg':'s00','start':0.,'effect_cues':[{'second':.5,'sound':'write'}]},
        {'seg':'s01','start':2.,'effect_cues':[{'second':.3,'sound':None}]}]}
    meta={'sfx_hits':2,'duck_during_speech_db':-35.,'duck_in_gaps_db':None,
        'sound_design':{'profile':'warm-notebook-v1','speech_music_margin_db':15.,
                        'action_sounds':[(.5,'write'),(1.76,'sweep')]}}
    assert assemble.sound_mix_failures(tl,meta)==[]
    meta['sound_design']['speech_music_margin_db']=5.
    assert assemble.sound_mix_failures(tl,meta)
    meta['sound_design']['speech_music_margin_db']=15.
    meta['sound_design']['action_sounds']=[(.5,'write'),(1.9,'sweep')]
    assert assemble.sound_mix_failures(tl,meta)


def test_music_ducks_before_speech_and_holds_through_sentence_gaps():
    import sound_design as sound
    sr = 1000
    tl = {'beats': [{'start':1., 'vo_dur':2., 'dur':2.3, 'effect_cues':[]}], 'duration':4.}
    env = sound.speech_envelope(tl, 4000, sr)
    assert env[0] == 0
    assert env[990] == 1
    assert env[1500] == 1
    assert env[3000] == 1
    assert env[3999] == pytest.approx(0)
    assert np.max(np.abs(np.diff(env))) < .02


def test_music_generation_is_repeatable_and_not_the_same_bar_forever():
    import sound_design as sound
    a = sound.music_loop('curious', sr=4000)
    b = sound.music_loop('curious', sr=4000)
    assert np.array_equal(a,b)
    assert np.isfinite(a).all() and np.max(np.abs(a)) < .95
    assert abs(a[-1]-a[0]) < .01
    assert not np.allclose(a[:4000], a[4000:8000])
    bar4=round(4000*60/sound.BPM)*16
    assert not np.allclose(a[2000:bar4],a[bar4+2000:bar4*2])


def test_music_bed_never_overwrites_the_approved_voice():
    import sound_design as sound
    sr = 4000
    voice = np.sin(np.arange(4*sr)*.1)*.15
    original = voice.copy()
    tl = {'duration':4., 'beats':[{'start':0.,'end':4.,'dur':4.,'vo_dur':3.5,
        'seg':'s00','effect_cues':[], 'bgm':'neutral'}]}
    music, effects, meta = sound.build(tl,voice,sr)
    assert np.array_equal(voice,original)
    assert music.shape == effects.shape == voice.shape
    assert meta['speech_music_margin_db'] >= 15
