"""Generate authorized original-voice auditions through Qwen's free public demo.

No reference recording, credentials, book source or private files are sent.
Save the queue event before waiting; reruns resume rather than submit twice.
"""
from __future__ import annotations

import argparse
from datetime import datetime,UTC
import hashlib
import json
from pathlib import Path
import time
from urllib.parse import urljoin,urlparse

import requests

import common

HOST='https://qwen-qwen3-tts.hf.space'
API=HOST+'/gradio_api/call/generate_voice_design'
FOLDER=common.MEDIA/'review'/'original-warm-voice-20261201'
SOURCE=common.ROOT/'tools/video/revisions/original-warm-voice-audition.json'


def audition_config(source_path=SOURCE):
    source=common.load_json(source_path)
    review_root=(common.MEDIA/'review').resolve()
    folder=(review_root/source.get('review_folder',FOLDER.name)).resolve()
    if folder.parent!=review_root:
        raise ValueError('Audition folder must be directly under media/video/review')
    return source,folder


def generate(variant_id,source_path=SOURCE,retry_failed=False):
    source,folder=audition_config(source_path)
    row=next((v for v in source['variants'] if v['id']==variant_id),None)
    if row is None:
        raise ValueError('Unknown audition variant: '+variant_id)
    if not variant_id or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789-' for c in variant_id):
        raise ValueError('Variant id must contain lowercase letters, digits or hyphens')
    folder.mkdir(parents=True,exist_ok=True)
    record_path=folder/f'{variant_id}-request.json'
    output=folder/f'{variant_id}.wav'
    payload={'data':[source['text'],source['language'],row['instruct']]}
    identity=hashlib.sha256(json.dumps(payload,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    previous=common.load_json(record_path,{})
    if previous and previous.get('payload_sha256')!=identity:
        raise ValueError('Audition prompt changed; use a new variant id')
    if output.exists() and previous.get('status')=='complete':
        if hashlib.sha256(output.read_bytes()).hexdigest()!=previous.get('audio_sha256'):
            raise ValueError('Saved audition audio hash changed')
        print('Already complete:',output,flush=True)
        return
    if previous.get('status')=='failed':
        if not retry_failed:
            raise ValueError('Previous attempt failed; inspect its saved error before using --retry-failed')
        stamp=datetime.now(UTC).strftime('%Y%m%dT%H%M%S%fZ')
        archive=folder/f'{variant_id}-failed-{stamp}.json'
        common.save_json(archive,previous)
        previous={'previous_attempt':archive.name}
    session=requests.Session()
    record=dict(previous,variant=variant_id,model=source['model'],payload_sha256=identity,
        text=source['text'],instruct=row['instruct'],endpoint=API)
    if not record.get('event_id'):
        record.update(status='submitting',submitted_at=datetime.now(UTC).isoformat())
        common.save_json(record_path,record)
        response=session.post(API,json=payload,timeout=(15,45))
        response.raise_for_status()
        record['event_id']=response.json()['event_id']
        record['status']='queued'
        common.save_json(record_path,record)
    print('Waiting for',variant_id,'event',record['event_id'],flush=True)
    event=''
    started=time.monotonic()
    with session.get(API+'/'+record['event_id'],stream=True,timeout=(15,55)) as response:
        response.raise_for_status()
        for raw in response.iter_lines(decode_unicode=True):
            if time.monotonic()-started>240:
                raise TimeoutError('Queue wait exceeded four minutes; event can be resumed')
            line=raw.decode('utf-8') if isinstance(raw,bytes) else raw
            if not line:
                continue
            if line.startswith('event: '):
                event=line[7:]
            elif line.startswith('data: '):
                data=json.loads(line[6:])
                if event=='error':
                    record.update(status='failed',error=data)
                    common.save_json(record_path,record)
                    raise RuntimeError(f'Official demo returned: {data}')
                if event!='complete':
                    continue
                if not data or data[0] is None:
                    record.update(status='failed',error=data)
                    common.save_json(record_path,record)
                    raise RuntimeError(f'Official demo did not return audio: {data}')
                url=urljoin(HOST,data[0]['url'])
                if urlparse(url).netloc!=urlparse(HOST).netloc:
                    raise ValueError('Unexpected audio download host')
                audio=session.get(url,timeout=(15,50))
                audio.raise_for_status()
                output.write_bytes(audio.content)
                seconds=common.wav_duration(output)
                record.update(status='complete',seconds=seconds,audio=output.name,
                    audio_sha256=hashlib.sha256(audio.content).hexdigest(),provider_status=data[1],
                    completed_at=datetime.now(UTC).isoformat())
                common.save_json(record_path,record)
                print(f'{output}: {seconds:.2f} seconds',flush=True)
                return
    raise RuntimeError('Queue stream ended without a result; saved event can be resumed')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--variant',required=True)
    parser.add_argument('--spec',type=Path,default=SOURCE)
    parser.add_argument('--retry-failed',action='store_true',
        help='After inspecting the saved error, archive a failed attempt and submit once more')
    args=parser.parse_args()
    generate(args.variant,args.spec,args.retry_failed)
