import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common
import narrate
import spec


def test_neural_cache_tracks_model_frontend_and_voice(monkeypatch):
    backend = SimpleNamespace(cache_identity=lambda voice: ('model-A', voice, 'frontend-1'))
    monkeypatch.setitem(sys.modules, 'kokoro_voice', backend)
    first = common.voice_cache_key('母线电压。', 'zf_xiaoxiao', '1.0', 'kokoro')
    backend.cache_identity = lambda voice: ('model-B', voice, 'frontend-1')
    assert first != common.voice_cache_key('母线电压。', 'zf_xiaoxiao', '1.0', 'kokoro')
    assert first != common.voice_cache_key('母线电压。', 'zf_xiaobei', '1.0', 'kokoro')


def test_unknown_engine_never_silently_uses_old_sapi(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(narrate, 'synth_sapi', lambda *a: calls.append(a))
    with pytest.raises(ValueError, match='engine'):
        narrate.synth_one('母线电压。', 'teacher', '+4%', tmp_path/'a.wav', 'typo', tries=1)
    assert not calls


def test_neural_timing_is_bound_to_actual_wav(tmp_path, monkeypatch):
    monkeypatch.setattr(common, 'TTS', tmp_path)
    backend = SimpleNamespace(cache_identity=lambda voice: ('model-A', voice, 'frontend-1'))
    monkeypatch.setitem(sys.modules, 'kokoro_voice', backend)
    text = '先核对全部许可，确认采样有效以后，再合主闸。'
    beat = {'vo':text, 'voice':'zf_xiaoxiao'}
    key = common.voice_cache_key(text, beat['voice'], '1.0', 'kokoro')
    wav = tmp_path/f'{key}.wav'
    wav.write_bytes(b'neural recording')
    common.save_json(wav.with_suffix('.timing.json'), {
        'engine':'kokoro', 'timing_version':3, 'text':text, 'seconds':7,
        'wav_sha256':hashlib.sha256(wav.read_bytes()).hexdigest(),
        'words':[{'index':i, 'length':1, 'text':c, 'second':i*.25} for i,c in enumerate(text)],
        'timing_source':'Kokoro synthesis phoneme durations',
    })
    result = spec.measured_timing(beat, '1.0', 7, engine='kokoro')
    assert 'Kokoro' in result['timing_source']
    assert ''.join(c[2] for c in result['caption_cues']) == text
    wav.write_bytes(b'changed recording')
    with pytest.raises(ValueError, match='stale'):
        spec.measured_timing(beat, '1.0', 7, engine='kokoro')


def test_selected_voice_reaches_chapter_production_without_sapi_processing():
    import lesson_production
    source = json.loads((Path(__file__).resolve().parents[1]/'lessons/I-C00-L01-current-loop.json').read_text(encoding='utf-8'))
    source['delivery'].update(voice='zf_xiaoxiao', voice_engine='kokoro', voice_rate='1.0')
    source['approval']['voice'] = {'confirmed':True}
    result = lesson_production.adapt(source)
    assert result['speech_timing'] == 'kokoro'
    assert result['voice_processing'] == 'none'
    assert {b['voice'] for _,b,_ in spec.beats(result)} == {'zf_xiaoxiao'}
