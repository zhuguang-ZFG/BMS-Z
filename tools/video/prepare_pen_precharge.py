"""Restore authored pen construction while reusing the reviewed voice and mix cues."""
from __future__ import annotations

import copy
import hashlib
import shutil

import common
import spec

BASE='m04-precharge-gate-enhanced'
SLUG='m04-precharge-gate-enhanced-pen'
USER_REPLY='同意及下一步，笔绘怎么没了？'


def build():
    source=copy.deepcopy(spec.load_spec(BASE))
    source['slug']=SLUG
    source['_note']='增强方案已获同意，用户指出笔绘丢失；本修订恢复逐笔电路、标号与曲线，待核对修复后的成片。'
    source['revision'].update(previous_effects_slug=BASE,
        reason='Restore missing circuit pen construction; preserve enhanced sound and approved narration')
    source['approval']['pen_correction']={
        'confirmed':True,'user_reply':USER_REPLY,
        'scope':'Proceed with enhanced direction and restore visible pen drawing; not an approval of future file hashes',
        'reviewed_video_sha256':{
            '16x9':'32a43479c51f54c0b30ec889ac711962ad0d59f4b3b9e8282845ac6ea2e8f889',
            '9x16':'2fe0dc9324db2585136312bcd6f5ebcbe8270a21c614d14a83a8703045c2fd54'}}
    source['approval']['finished_video']={'confirmed':False,
        'reason':'User approved proceeding but reported missing pen; corrected files have not yet been viewed'}
    for _,beat,i in spec.beats(source):
        if i in (0,1,6,7):
            beat['pen_drawing']={'mode':'curve-follow','brand':'小电讲电路'}
        elif i==2:
            beat['pen_drawing']={'mode':'construct','start':.4,'duration':10.4,
                'order':['400 V source','K2 branch','Rpre = 170 Ω','Cdc = 1 mF','return','K1'],
                'brand':'小电讲电路'}
        elif i==3:
            beat['pen_drawing']={'mode':'annotate','brand':'小电讲电路','marks':[
                {'start':.25,'duration':1.25,'points':[[330,78],[385,78]]},
                {'start':3.5,'duration':1.25,'points':[[348,263],[411,263]]},
                {'cue':'permit','duration':1.25,'points':[[462,227],[476,241],[504,210]]}]}
        elif i==10:
            beat['pen_drawing']={'mode':'annotate','brand':'小电讲电路','marks':[
                {'start':1.3,'duration':1.2,'points':[[330,78],[385,78]]},
                {'start':3.7,'duration':1.2,'points':[[348,263],[411,263]]}]}
    target=common.ROOT/'tools/video/revisions'/f'{SLUG}.json'
    if target.exists():
        current=common.load_json(target)
        # Regenerating a spec must not erase a later, explicit final review.
        if current.get('approval',{}).get('finished_video',{}).get('confirmed'):
            raise ValueError('This revision is already approved; create another version before rebuilding')
    common.save_json(target,source)
    work=common.EPISODES/SLUG
    work.mkdir(parents=True,exist_ok=True)
    shutil.copy2(common.EPISODES/BASE/'durations.json',work/'durations.json')
    metadata=common.load_json(common.EPISODES/BASE/'narrate.json')
    metadata.update(slug=SLUG,reused_from=BASE)
    common.save_json(work/'narrate.json',metadata)
    timeline=spec.timeline(SLUG)
    previous=spec.timeline(BASE)
    for a,b in zip(timeline['beats'],previous['beats'],strict=True):
        assert {k:v for k,v in a.items() if k!='pen_drawing'} == b
    assert spec.srt(timeline)==spec.srt(previous)
    (work/'episode.srt').write_text(spec.srt(timeline),encoding='utf-8')
    voice_identity=[]
    for beat in timeline['beats']:
        key=common.voice_cache_key(beat['vo'],beat['voice'],beat['rate'],'kokoro')
        voice_identity.append({'id':beat['id'],'wav_sha256':hashlib.sha256((common.TTS/f'{key}.wav').read_bytes()).hexdigest()})
    common.save_json(work/'voice-reuse.json',{'base':BASE,'slug':SLUG,'voice_files':voice_identity})
    common.save_json(work/'voice-identity-check.json',{
        'base':BASE,'voice_files':len(voice_identity),'narration_and_timing_identical':True,
        'subtitles_identical':True,'sound_cues_identical':True,'seconds':timeline['duration']})
    print(f'{SLUG}: {timeline["duration"]:.4f}s; same 12 voice files, subtitles and sound cues')


if __name__=='__main__':
    build()
