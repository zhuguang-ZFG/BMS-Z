from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import common
import narrate
import assemble


def test_sapi_selects_configured_voice_instead_of_windows_default(tmp_path,monkeypatch):
    def run(args,**kwargs):
        script=Path(args[5]).read_text(encoding='utf-8-sig')
        assert '$s.SelectVoice($VoiceName)' in script
        assert "$ErrorActionPreference = 'Stop'" in script
        assert args[-1]==common.SAPI_NAMES['teacher']
        Path(args[-2]).write_bytes(b'fake wave for subprocess stub'*100)
        return SimpleNamespace(returncode=0,stderr='',stdout='')
    monkeypatch.setattr(narrate.subprocess,'run',run)
    monkeypatch.setattr(narrate,'to_wav',lambda src,dst:dst.write_bytes(src.read_bytes()))
    path=tmp_path/'voice.wav'
    narrate.synth_sapi('你看，母线停住了。',path)
    assert path.stat().st_size>512


def test_explicit_voice_invalidates_old_default_voice_cache(tmp_path,monkeypatch):
    text,role,rate='你看，母线停住了。','teacher','+4%'
    key=common.voice_cache_key(text,role,rate,'sapi')
    assert key!=common.sha(text,role,rate,'sapi')
    assert common.voice_cache_key(text,role,rate,'edge')==common.sha(text,role,rate,'edge')
    monkeypatch.setattr(common,'TTS',tmp_path)
    expected=tmp_path/f'{key}.wav'
    expected.write_bytes(b'test')
    assert assemble.voice_path({'vo':text,'voice':role,'rate':rate,'id':'opening'},'sapi')==expected
    monkeypatch.setitem(common.SAPI_NAMES,role,'Another explicit voice')
    assert common.voice_cache_key(text,role,rate,'sapi')!=key
