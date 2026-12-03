"""Reuse the user-approved original male reference through Qwen's public demo.

Requests are sequential, recorded before waiting, and never automatically retried.
Only the approved generated reference and the selected narration are uploaded.
"""
from __future__ import annotations

import argparse
from datetime import datetime, UTC
import hashlib
import json
import time
from urllib.parse import urljoin, urlparse
import uuid

import requests

import common
import spec
from voice_design_audition import HOST

PROFILE=common.ROOT/'tools/video/revisions/xiaodian-warm-male.json'
API=HOST+'/gradio_api'
BASE='m04-precharge-gate-enhanced-pen'
WORK=common.MEDIA/'work'/'qwen-male-precharge'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require_cloning_enabled():
    profile=common.load_json(PROFILE)
    if profile.get('cloning_enabled') is not True:
        raise RuntimeError('Voice cloning is disabled by the user; do not resume downloads or synthesis.')
    return profile


def reference():
    profile=require_cloning_enabled()
    path=common.ROOT/profile['reference_audio']
    if not profile['approval']['confirmed'] or sha(path)!=profile['reference_sha256']:
        raise ValueError('Original reference is unapproved or its hash changed')
    return profile,path


def generate(index):
    profile,ref=reference()
    beats=list(spec.beats(spec.load_spec(BASE)))
    if index<0 or index>=len(beats):
        raise ValueError('Beat index outside episode')
    text=beats[index][1]['vo']
    WORK.mkdir(parents=True,exist_ok=True)
    output=WORK/f'beat-{index:02d}.wav'
    record_path=output.with_suffix('.request.json')
    identity={'text':text,'reference_sha256':profile['reference_sha256'],
        'reference_text':profile['reference_text'],'model':profile['clone_model'],
        'language':'Chinese','x_vector_only':False}
    key=hashlib.sha256(json.dumps(identity,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    record=common.load_json(record_path,{})
    if record and record.get('identity_sha256')!=key:
        raise ValueError('Request inputs changed; use another revision')
    if record.get('status')=='complete':
        if not output.exists() or sha(output)!=record['audio_sha256']:
            raise ValueError('Completed audio hash mismatch')
        print('Cached:',output,flush=True)
        return
    if record.get('status')=='failed':
        raise ValueError('Prior request failed; inspect saved error before retrying')
    record.update(identity,identity_sha256=key,source_episode=BASE,beat=index)
    session=requests.Session()
    if not record.get('event_id'):
        config=session.get(HOST+'/config',timeout=(15,40))
        config.raise_for_status()
        dependency=next(d for d in config.json()['dependencies'] if d['api_name']=='generate_voice_clone')
        with ref.open('rb') as source:
            upload=session.post(API+'/upload',files={'files':(ref.name,source,'audio/wav')},timeout=(15,45))
        upload.raise_for_status()
        paths=upload.json()
        if not isinstance(paths,list) or len(paths)!=1 or not isinstance(paths[0],str):
            raise ValueError('Unexpected upload result')
        file_data={'path':paths[0],'orig_name':ref.name,'mime_type':'audio/wav',
            'meta':{'_type':'gradio.FileData'}}
        record.update(status='submitting',session_hash=uuid.uuid4().hex,
            submitted_at=datetime.now(UTC).isoformat(),endpoint=API+'/queue/join')
        common.save_json(record_path,record)
        payload={'data':[file_data,profile['reference_text'],text,'Chinese',False,'1.7B'],
            'fn_index':dependency['id'],'session_hash':record['session_hash']}
        response=session.post(API+'/queue/join',json=payload,timeout=(15,45))
        response.raise_for_status()
        result=response.json()
        if not result.get('event_id'):
            record.update(status='failed',error=result)
            common.save_json(record_path,record)
            raise RuntimeError(f'Queue rejected request: {result}')
        record.update(event_id=result['event_id'],status='queued')
        common.save_json(record_path,record)
    print('Waiting for male beat',index,'event',record['event_id'],flush=True)
    started=time.monotonic()
    with session.get(API+'/queue/data',params={'session_hash':record['session_hash']},
                     stream=True,timeout=(15,55)) as response:
        response.raise_for_status()
        for raw in response.iter_lines(decode_unicode=True):
            if time.monotonic()-started>240:
                raise TimeoutError('Queue exceeded four minutes; saved event may be resumed')
            line=raw.decode('utf-8') if isinstance(raw,bytes) else raw
            if not line or not line.startswith('data: '):
                continue
            message=json.loads(line[6:])
            if message.get('event_id')!=record['event_id']:
                continue
            if message.get('msg')!='process_completed':
                continue
            result=message.get('output',{})
            data=result.get('data') or []
            if not message.get('success') or not data or data[0] is None:
                record.update(status='failed',error=result)
                common.save_json(record_path,record)
                raise RuntimeError(f'Official demo failed: {result}')
            url=urljoin(HOST,data[0]['url'])
            if urlparse(url).netloc!=urlparse(HOST).netloc:
                raise ValueError('Unexpected output host')
            audio=session.get(url,timeout=(15,50))
            audio.raise_for_status()
            partial=output.with_suffix('.part.wav')
            partial.write_bytes(audio.content)
            seconds=common.wav_duration(partial)
            if not 1<seconds<90:
                raise ValueError('Unexpected output duration')
            partial.replace(output)
            record.update(status='complete',audio=output.name,seconds=seconds,
                audio_sha256=sha(output),provider_status=data[1],
                completed_at=datetime.now(UTC).isoformat())
            common.save_json(record_path,record)
            print(output,seconds,'seconds',flush=True)
            return
    raise RuntimeError('Queue ended without result; saved event retained')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--beat',type=int,required=True)
    generate(parser.parse_args().beat)
