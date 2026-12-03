"""Render the approved opening only, with an explicitly selected local female voice."""
from __future__ import annotations

import json
import sys
import wave

import common
import narrate
import spec

SLUG='m04-precharge-gate'


def main():
    if hasattr(sys.stdout,'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    common.ensure_dirs()
    source=spec.load_spec(SLUG)
    beats=list(spec.beats(source))
    seg,beat,index=beats[0]
    opening=beat['vo']+beats[1][1]['vo'].split('。',1)[0]+'。'
    folder=common.MEDIA/'review'/f'{SLUG}-20261201'
    folder.mkdir(parents=True,exist_ok=True)
    dst=folder/'opening-huihui.wav'
    narrate.synth_sapi(opening,dst,'teacher')
    common.trim_silence(dst)
    duration=common.wav_duration(dst)
    common.ff('-loglevel','error','-i',str(dst),'-c:a','libmp3lame','-b:a','192k',str(dst.with_suffix('.mp3')))
    with wave.open(str(dst),'rb') as wav:
        details={'channels':wav.getnchannels(),'sample_rate':wav.getframerate(),'sample_width':wav.getsampwidth(),'frames':wav.getnframes()}
    # This is a measured one-beat sample timeline, never an episode duration table.
    sample={'beats':[{'start':0.0,'vo_dur':duration,'vo':opening}]}
    dst.with_suffix('.srt').write_text(spec.srt(sample),encoding='utf-8')
    meta={'kind':'opening-voice-sample','slug':SLUG,'beat':spec.beat_id(seg,beat,index),
          'voice':common.SAPI_NAMES['teacher'],'engine':'sapi','sapi_rate':1,
          'seconds':duration,'text':opening,'audio':details,
          'excerpt':'完整开场第一拍，加第二拍第一句；不作为整集时间轴',
          'caption_timing':'word-count-weighted inside measured opening duration; not word alignment',
          'content_confirmed':True,'full_episode_recorded':False}
    common.save_json(dst.with_suffix('.json'),meta)
    print(json.dumps(meta,ensure_ascii=False,indent=2))
    print(dst.with_suffix('.mp3'))


if __name__=='__main__':
    main()
