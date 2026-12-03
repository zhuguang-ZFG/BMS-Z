"""Local CPU test of the approved original narrator with pinned Qwen Base 0.6B."""
from __future__ import annotations

import argparse
from datetime import datetime, UTC
import hashlib
import os
from pathlib import Path
import subprocess
import time

import common
import spec
from qwen_clone import BASE,reference,require_cloning_enabled,sha

MODEL='Qwen/Qwen3-TTS-12Hz-0.6B-Base'
REVISION='5d83992436eae1d760afd27aff78a71d676296fc'
MODEL_DIR=common.ROOT/'.local/models/qwen3-tts-base06'
WORK=common.MEDIA/'work'/'qwen-male-precharge-local'


def file_sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def download():
    """Resume official ModelScope weights; verify hashes from the pinned HF revision."""
    require_cloning_enabled()
    MODEL_DIR.mkdir(parents=True,exist_ok=True)
    weights={
        'model.safetensors':('180b3b10eb1c9f1b4db7806d5475bae3071c0243c299d49926bab1da3b6946f6',1829344272),
        'speech_tokenizer/model.safetensors':('836b7b357f5ea43e889936a3709af68dfe3751881acefe4ecf0dbd30ba571258',682293092)}
    for name,(expected,size) in weights.items():
        target=MODEL_DIR/name
        if target.exists() and target.stat().st_size==size and file_sha(target)==expected:
            print('Verified:',name,flush=True)
            continue
        partial=Path(str(target)+'.ms-part')
        partial.parent.mkdir(parents=True,exist_ok=True)
        if not partial.exists() or partial.stat().st_size<size:
            print('Downloading/resuming:',name,flush=True)
            subprocess.run(['curl.exe','-sS','-L','--fail','--connect-timeout','15',
                '--max-time','1800','--speed-limit','10240','--speed-time','60','-C','-',
                f'https://modelscope.cn/models/{MODEL}/resolve/master/{name}',
                '-o',str(partial)],check=True)
        if partial.stat().st_size!=size or file_sha(partial)!=expected:
            raise ValueError('Model weight failed pinned checksum: '+name)
        partial.replace(target)
    for name in ('config.json','generation_config.json','merges.txt','preprocessor_config.json',
                 'tokenizer_config.json','vocab.json','speech_tokenizer/config.json',
                 'speech_tokenizer/configuration.json','speech_tokenizer/preprocessor_config.json'):
        target=MODEL_DIR/name
        if target.exists():
            continue
        print('Downloading pinned configuration:',name,flush=True)
        partial=Path(str(target)+'.part')
        subprocess.run(['curl.exe','-sS','-L','--fail','--connect-timeout','15','--max-time','120',
            f'https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}','-o',str(partial)],check=True)
        partial.replace(target)
    common.save_json(MODEL_DIR/'local-source.json',{'model':MODEL,'revision':REVISION})
    print('Model ready:',MODEL_DIR,flush=True)


def run(indices):
    profile,ref=reference()
    os.environ['HF_HUB_OFFLINE']='1'
    os.environ['TRANSFORMERS_OFFLINE']='1'
    os.environ['TOKENIZERS_PARALLELISM']='false'
    import psutil
    import numpy as np
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel

    source=common.load_json(MODEL_DIR/'local-source.json',{})
    if source!={'model':MODEL,'revision':REVISION}:
        raise ValueError('Download pinned model first')
    beats=list(spec.beats(spec.load_spec(BASE)))
    if any(i<0 or i>=len(beats) for i in indices):
        raise ValueError('Invalid beat')
    WORK.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(6)
    torch.set_num_interop_threads(1)
    started=time.monotonic()
    process=psutil.Process()
    print('Loading CPU model; available RAM GiB:',round(psutil.virtual_memory().available/2**30,2),flush=True)
    model=Qwen3TTSModel.from_pretrained(str(MODEL_DIR),device_map='cpu',dtype=torch.float32,
        attn_implementation='sdpa',local_files_only=True)
    print('Creating reusable reference prompt',flush=True)
    prompt=model.create_voice_clone_prompt(ref_audio=str(ref),ref_text=profile['reference_text'],
        x_vector_only_mode=False)
    setup_seconds=time.monotonic()-started
    print('Setup seconds:',round(setup_seconds,2),'RSS GiB:',round(process.memory_info().rss/2**30,2),flush=True)
    for index in indices:
        text=beats[index][1]['vo']
        output=WORK/f'beat-{index:02d}.wav'
        record_path=output.with_suffix('.request.json')
        record={'model':MODEL,'revision':REVISION,'reference_sha256':profile['reference_sha256'],
            'text':text,'beat':index,'engine':'qwen-local-cpu','dtype':'float32','seed':42,
            'sample_parameters':{'max_new_tokens':1024,'non_streaming_mode':True},
            'setup_seconds':setup_seconds,'status':'generating'}
        old=common.load_json(record_path,{})
        if old.get('status')=='complete':
            if old.get('text')!=text or old.get('reference_sha256')!=profile['reference_sha256'] or sha(output)!=old['audio_sha256']:
                raise ValueError('Cached local speech changed')
            print('Cached:',output,flush=True)
            continue
        common.save_json(record_path,record)
        torch.manual_seed(42)
        started=time.monotonic()
        print('Generating beat',index,flush=True)
        try:
            wavs,sr=model.generate_voice_clone(text=text,language='Chinese',voice_clone_prompt=prompt,
                non_streaming_mode=True,max_new_tokens=1024)
            audio=np.asarray(wavs[0])
            if not np.isfinite(audio).all() or not 1<len(audio)/sr<80:
                raise ValueError('Invalid generated audio')
            sf.write(output,audio,sr,subtype='PCM_16')
            record.update(status='complete',seconds=len(audio)/sr,generation_seconds=time.monotonic()-started,
                audio_sha256=sha(output),sample_rate=sr,peak=float(np.abs(audio).max()),
                clipped_samples=int(np.count_nonzero(np.abs(audio)>=.999)),
                rss_gib=process.memory_info().rss/2**30,completed_at=datetime.now(UTC).isoformat())
            common.save_json(record_path,record)
            print(index,'audio',record['seconds'],'s; generation',round(record['generation_seconds'],1),'s',flush=True)
        except Exception as exc:
            record.update(status='failed',error=f'{type(exc).__name__}: {exc}')
            common.save_json(record_path,record)
            raise


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--download',action='store_true')
    parser.add_argument('--beats',type=int,nargs='+')
    args=parser.parse_args()
    if args.download:
        download()
    elif args.beats:
        run(args.beats)
    else:
        parser.error('Choose --download or --beats')
