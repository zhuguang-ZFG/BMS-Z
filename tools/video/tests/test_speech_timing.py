from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import common
import compose
import spec
import assemble


def test_measured_captions_follow_word_events_and_reject_stale_pcm(tmp_path,monkeypatch):
    monkeypatch.setattr(common,'TTS',tmp_path)
    text='先核对全部许可，确认采样有效以后，再合主闸。'
    beat={'vo':text,'voice':'teacher'}
    beat['effects']=[{'name':'permission','phrase':'全部许可','sound':'mark','quiet':True}]
    key=common.voice_cache_key(text,'teacher','+4%','sapi')
    wav=tmp_path/f'{key}.wav'
    wav.write_bytes(b'approved pcm fixture')
    words=[{'index':i,'length':1,'text':c,'second':i*.25} for i,c in enumerate(text)]
    common.save_json(wav.with_suffix('.timing.json'),{
        'text':text,'seconds':7,'words':words,'timing_version':2,
        'wav_sha256':hashlib.sha256(wav.read_bytes()).hexdigest()})
    measured=spec.measured_timing(beat,'+4%',7)
    cues=measured['caption_cues']
    assert ''.join(c[2] for c in cues)==text
    assert cues[0][0]==0 and cues[-1][1]==7
    assert all(a<b for a,b,_ in cues)
    assert measured['effect_cues'][0]['second']==pytest.approx(text.index('全部许可')*.25)
    assert measured['effect_cues'][0]['quiet'] is True
    beat['effects'][0]['phrase']='不存在的短语'
    with pytest.raises(ValueError,match='unique'):
        spec.measured_timing(beat,'+4%',7)
    beat['effects'][0]['phrase']='全部许可'
    wav.write_bytes(b'recorded again')
    with pytest.raises(ValueError,match='stale'):
        spec.measured_timing(beat,'+4%',7)


def test_clip_time_mapping_holds_until_permission_then_advances_monotonically():
    beat={'clip_cues':[[0,0],[12,3],[13,4.6],[14,6.4],[15,8.2],[16,9.966667]]}
    frames=[compose.clip_frame_index(beat,i) for i in range(500)]
    assert frames==sorted(frames)
    assert max(frames[:12*30]) < 3*30+1
    assert frames[13*30]==138
    assert frames[-1]==299
    assert compose.clip_frame_index({},333)==333


def test_sapi_peak_control_preserves_timing_and_attenuates_sustained_peaks(monkeypatch):
    monkeypatch.setattr(spec,'load_spec',lambda slug:{'voice_processing':'sapi-gentle'})
    monkeypatch.setattr(assemble,'narrate_engine',lambda slug:'sapi')
    t=np.arange(48000)/48000
    x=.06*np.sin(2*np.pi*220*t)
    x[20000:26000]*=12
    y=assemble.prepare_voice(x,'test')
    assert y.shape==x.shape and np.isfinite(y).all()
    assert np.max(np.abs(y[21000:26000])) < .7*np.max(np.abs(x[21000:26000]))
    # The DC blocker changes phase slightly, but must not move speech by an audible delay.
    lag=np.argmax(np.correlate(y[:2000],x[:2000],mode='full'))-1999
    assert abs(lag) <= assemble.SR*.001


def test_sapi_voice_processing_removes_dc_without_moving_the_envelope(monkeypatch):
    monkeypatch.setattr(spec,'load_spec',lambda slug:{'voice_processing':'sapi-gentle'})
    monkeypatch.setattr(assemble,'narrate_engine',lambda slug:'sapi')
    t=np.arange(3*assemble.SR)/assemble.SR
    # A positive recording offset persists through peak compression and is then amplified.
    x=.01+.06*np.sin(2*np.pi*220*t)
    x[:assemble.SR//2]=0
    x[2*assemble.SR:]=0
    y=assemble.prepare_voice(x,'test')
    assert y.shape==x.shape
    assert abs(float(y.mean())) < .0001
    assert np.max(np.abs(y[:assemble.SR//2])) < 1e-8
    assert np.max(np.abs(y[-assemble.SR//2:])) < .0001
    assert np.sqrt(np.mean(y[assemble.SR:2*assemble.SR]**2)) == pytest.approx(.06/np.sqrt(2),rel=.01)
