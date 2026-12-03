"""Create an explicitly unapproved effects revision using the approved voice PCM."""
from __future__ import annotations

import copy
import hashlib
import json
import shutil

import common
import spec

BASE='m04-precharge-gate-xiaoxiao'
SLUG='m04-precharge-gate-enhanced'


def build():
    source=copy.deepcopy(spec.load_spec(BASE))
    source.update(slug=SLUG,motion_profile='precharge-directed',sound_design='warm-notebook-v1')
    source['_note']='2026-12-01 用户要求预充也增强，审阅后再换源。人声和语速沿用已确认小晓录音；新版动效与混音待成片审阅。'
    source['revision']['previous_review_slug']=BASE
    source['revision']['reason']='User requested richer effects and background music; review before same-archive replacement'
    source['approval']['finished_video']={'confirmed':False,'reason':'new visuals and music require review'}
    source['approval']['effects']={'confirmed':True,'user_reply':'预充也增强，审阅后再换源',
        'scope':'prepare enhanced review video; do not replace published archive before review'}
    cues={
      0:[('plateau','四十伏','write',False)],
      1:[('voltage','三百八十伏','write',True),('difference','二十伏','write',True)],
      2:[],
      3:[('parameter','先合预充','write',False),('permit','许可齐了','mark',False),
         ('observed','确认动作以后','confirm',False),('handover','再断预充','mark',False)],
      4:[('evidence0','已发送','mark',False),('evidence1','辅助触点','mark',False),
         ('evidence2','主回路','mark',False),('evidence3','数据来自哪里','mark',False)],
      5:[('current','二点三五安',None,True),('power','九百四十一瓦',None,True),
         ('energy95','一百五十二焦','mark',True),('steady','理想稳态','mark',True)],
      6:[('voltage','九成五','write',True),('difference','这些是算例时间',None,True)],
      7:[('plateau','四十伏','write',True)],
      8:[('candidate0','支路没通','mark',False),('candidate1','负载太重','mark',False),
         ('candidate2','参数不对','mark',False),('candidate3','测量出了问题','mark',False)],
      9:[('evidence0','命令','mark',False),('evidence1','辅助状态','mark',False),
         ('evidence2','主回路观测','mark',False),('evidence3','时间信息','mark',False)],
      10:[],11:[]}
    for _seg,beat,i in spec.beats(source):
        beat['effects']=[]
        for name,phrase,sound,quiet in cues[i]:
            if beat['vo'].count(phrase)!=1:
                raise ValueError(f'{i}: {phrase!r} does not occur exactly once')
            beat['effects'].append({'name':name,'phrase':phrase,'duration':.85,'sound':sound,'quiet':quiet})
        if beat['layout']=='card':
            # Additional explanation now lives in the drawn circuit/notes.
            beat['on_screen']=beat['on_screen'][:2]
    path=common.ROOT/'tools/video/revisions'/f'{SLUG}.json'
    common.save_json(path,source)
    target=common.EPISODES/SLUG
    target.mkdir(parents=True,exist_ok=True)
    shutil.copy2(common.EPISODES/BASE/'durations.json',target/'durations.json')
    meta=common.load_json(common.EPISODES/BASE/'narrate.json')
    meta.update(slug=SLUG,reused_from=BASE,reason='exact approved words, voice, rate and WAV cache')
    common.save_json(target/'narrate.json',meta)
    tl=spec.timeline(SLUG)
    (target/'episode.srt').write_text(spec.srt(tl),encoding='utf-8')
    voice_identity=[]
    for beat in tl['beats']:
        key=common.voice_cache_key(beat['vo'],beat['voice'],beat['rate'],'kokoro')
        wav=common.TTS/f'{key}.wav'
        voice_identity.append({'id':beat['id'],'wav_sha256':hashlib.sha256(wav.read_bytes()).hexdigest()})
    common.save_json(target/'voice-reuse.json',{'base':BASE,'slug':SLUG,'voice_files':voice_identity})
    print(json.dumps({'slug':SLUG,'seconds':tl['duration'],'voice':'unchanged approved PCM',
        'effects':sum(len(b['effect_cues']) for b in tl['beats']),'finished_video_approved':False},ensure_ascii=False))


if __name__=='__main__':
    build()
