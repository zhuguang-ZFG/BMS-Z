"""Pinned, offline Kokoro narration with synthesis-frame character alignment.

Uses the cached model and supported stock voices. Final voice selection is recorded
separately from engine support. Timing comes from
the generated phoneme durations, not old SAPI events or proportional text length.
These are synthesis alignments, not independent acoustic measurements.
"""
from __future__ import annotations

import functools
import hashlib
import os
from pathlib import Path
import re
import sys

import common
import circuit_pronunciation as terms

MODEL_REVISION = 'f3ff3571791e39611d31c381e3a41a3af07b4987'
MODEL_SHA256 = '496dba118d1a58f5f3db2efc88dbdc216e0483fc89fe6e47ee1f2c53f18ad1e4'
LIBRARY_REVISION = 'dfb907a02bba8152ca444717ca5d78747ccb4bec'
MISAKI_REVISION = 'fba1236595f2d2bf21d414ba6e57d25256afada3'
FRONTEND_VERSION = 'zh-aligned-letters-v1;sentence-gap=.18;seed=1;trim=.02'
VOICES = {'zf_xiaoxiao', 'zf_xiaobei', 'zm_yunxi', 'zm_yunjian'}
PUNCTUATION = {'、':', ', '，':', ', '。':'. ', '．':'. ', '！':'! ',
               '：':': ', '；':'; ', '？':'? ', '（':' (', '）':') '}
LETTERS = dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ', (
    'ˈeɪ','bˈiː','sˈiː','dˈiː','ˈiː','ˈɛf','dʒˈiː','ˈeɪtʃ','ˈaɪ',
    'dʒˈeɪ','kˈeɪ','ˈɛl','ˈɛm','ˈɛn','ˈoʊ','pˈiː','kjˈuː','ˈɑɹ',
    'ˈɛs','tˈiː','jˈuː','vˈiː','dˈʌbəljuː','ˈɛks','wˈaɪ','zˈiː'), strict=False))


def model_dir():
    return Path(os.environ.get('BMS_KOKORO_MODEL_DIR',
        'C:/Users/zhugu/.cache/huggingface/hub/models--hexgrad--Kokoro-82M/snapshots/'+MODEL_REVISION))


@functools.lru_cache(maxsize=2)
def cache_identity(voice):
    if voice not in VOICES:
        raise ValueError(f'Unsupported Kokoro voice: {voice}')
    pack = model_dir()/f'voices/{voice}.pt'
    return (MODEL_SHA256, hashlib.sha256(pack.read_bytes()).hexdigest(),
            LIBRARY_REVISION, MISAKI_REVISION, FRONTEND_VERSION)


def dependencies():
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['TRANSFORMERS_OFFLINE'] = '1'
    paths = [common.ROOT/'.local/audio-review-deps',
             common.ROOT/'tmp/kokoro-review-source', common.ROOT/'tmp/misaki-audio-review']
    for path in reversed(paths):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))


def aligned_phonemes(text):
    """Preserve Misaki's word segmentation and per-character source positions."""
    dependencies()
    import jieba
    from pypinyin import lazy_pinyin, Style
    from misaki.zh import ZHG2P

    phonemes, spans = '', []
    spoken, overrides = terms.readings(text)
    for match in re.finditer(r'[\u4e00-\u9fff]+|[^\u4e00-\u9fff]+', spoken):
        segment = match.group()
        if '\u4e00' <= segment[0] <= '\u9fff':
            for wi, (word, start, _) in enumerate(jieba.tokenize(segment)):
                if wi:
                    phonemes += ' '
                readings = lazy_pinyin(word, style=Style.TONE3, neutral_tone_with_five=True)
                if len(readings) != len(word):
                    raise ValueError(f'Cannot align Chinese word: {word}')
                for ci, (_char, reading) in enumerate(zip(word, readings, strict=True)):
                    ipa = ZHG2P.py2ipa(reading).replace(chr(815), '')
                    position = match.start()+start+ci
                    spans.append({'index':position, 'length':1,
                                  'text':text[position], 'phoneme_start':len(phonemes),
                                  'phoneme_end':len(phonemes)+len(ipa)})
                    phonemes += ipa
        else:
            for ci, char in enumerate(segment):
                if match.start()+ci in overrides:
                    ipa = overrides[match.start()+ci]
                elif char.isascii() and char.isalpha():
                    ipa = LETTERS[char.upper()]
                elif char.isdigit():
                    raise ValueError('Write narration numbers in spoken Chinese for unambiguous alignment')
                else:
                    ipa = PUNCTUATION.get(char, char)
                spans.append({'index':match.start()+ci, 'length':1, 'text':char,
                              'phoneme_start':len(phonemes), 'phoneme_end':len(phonemes)+len(ipa)})
                phonemes += ipa
    lead = len(phonemes)-len(phonemes.lstrip())
    phonemes = phonemes.strip()
    for span in spans:
        for key in ('phoneme_start','phoneme_end'):
            span[key] = min(len(phonemes), max(0, span[key]-lead))
    return phonemes, spans


def sentence_spans(text):
    return [(m.start(), m.group()) for m in re.finditer(r'[^。！？.!?]*[。！？.!?]+|[^。！？.!?]+$', text)
            if m.group().strip()]


@functools.lru_cache(maxsize=1)
def runtime():
    dependencies()
    import torch
    from loguru import logger
    logger.remove()
    from kokoro.model import KModel
    cached = model_dir()
    actual = hashlib.sha256((cached/'kokoro-v1_0.pth').read_bytes()).hexdigest()
    if actual != MODEL_SHA256:
        raise ValueError('Model differs from the approved audition')
    torch.set_num_threads(6)
    model = KModel(repo_id='hexgrad/Kokoro-82M', config=str(cached/'config.json'),
                   model=str(cached/'kokoro-v1_0.pth')).eval()
    return model


def synth(text, voice, rate, dst):
    import numpy as np
    from scipy.signal import resample_poly

    identity = cache_identity(voice)
    speed = float(rate)
    if not .8 <= speed <= 1.2:
        raise ValueError('Kokoro speed must be between .8 and 1.2')
    model = runtime()
    import torch
    torch.manual_seed(1)
    pack = torch.load(model_dir()/f'voices/{voice}.pt', weights_only=True)
    parts, words, sentences, offset = [], [], [], 0
    for index, sentence in sentence_spans(text):
        ps, spans = aligned_phonemes(sentence)
        # KModel filters unknown characters. Preserve the same mapping explicitly;
        # missing spoken phonemes must fail, punctuation may be silent.
        offsets = [0]
        filtered = ''
        for char in ps:
            if char in model.vocab:
                filtered += char
            elif char.isalpha() or char in '→↗↓↘':
                raise ValueError(f'Unrepresented spoken phoneme: {char!r}')
            offsets.append(len(filtered))
        if not 0 < len(filtered) <= 510:
            raise ValueError('Sentence is empty or exceeds the model context; split at a natural boundary')
        output = model(filtered, pack[len(filtered)-1], speed=speed, return_output=True)
        waveform = output.audio.numpy()
        durations = output.pred_dur.numpy()
        if len(durations) != len(filtered)+2 or not np.isfinite(waveform).all():
            raise ValueError('Invalid synthesis durations/audio')
        if abs(len(waveform)-int(durations.sum())*600) > 600:
            raise ValueError('Phoneme frame count does not match generated PCM')
        cumulative = np.cumsum(np.r_[0, durations])
        for span in spans:
            # Upstream join_timestamps uses 40 Hz and a 3-frame boundary offset.
            at = max(0., (float(cumulative[1+offsets[span['phoneme_start']]])-3)/40)
            at = min(at, max(0., len(waveform)/24000-1/24000))
            words.append({'index':index+span['index'], 'length':1, 'text':span['text'],
                          'second':offset/24000+at})
        sentences.append({'index':index, 'text':sentence, 'start':offset/24000,
                          'seconds':len(waveform)/24000})
        gap = np.zeros(round(.18*24000), dtype=np.float32)
        parts.extend([waveform, gap])
        offset += len(waveform)+len(gap)
    audio = resample_poly(np.concatenate(parts), 2, 1)
    peak = float(np.max(np.abs(audio)))
    # Reject broken source audio; never silently clip it in write_wav.
    if peak >= 1 or peak < 1e-4:
        raise ValueError(f'Invalid raw narration peak: {peak}')
    common.write_wav(dst, audio)
    recorded, sr = common.read_wav(dst)
    active = np.flatnonzero(np.max(np.abs(recorded), axis=1) > .02*np.max(np.abs(recorded)))
    lead = max(0, int(active[0])-int(.010*sr))/sr
    common.trim_silence(dst)
    seconds = common.wav_duration(dst)
    for word in words:
        word['second'] = round(min(seconds-1/sr, max(0, word['second']-lead)), 6)
    common.save_json(dst.with_suffix('.timing.json'), {
        'engine':'kokoro', 'voice':voice, 'speed':speed, 'text':text,
        'wav_sha256':hashlib.sha256(dst.read_bytes()).hexdigest(), 'timing_version':3,
        'seconds':seconds, 'words':words, 'sentences':sentences,
        'lead_trim_seconds':lead, 'timing_source':'Kokoro synthesis phoneme durations (40 Hz)',
        'offline':True, 'cache_identity':identity,
        'model_revision':MODEL_REVISION, 'library_revision':LIBRARY_REVISION,
        'misaki_revision':MISAKI_REVISION, 'frontend':FRONTEND_VERSION,
        'term_lexicon':terms.VERSION if terms.TOKENS.search(text) else None,
    })


def cache_valid(path, text):
    meta = common.load_json(path.with_suffix('.timing.json'), {})
    return (path.exists() and meta.get('text') == text and meta.get('timing_version') == 3
            and meta.get('wav_sha256') == hashlib.sha256(path.read_bytes()).hexdigest())
