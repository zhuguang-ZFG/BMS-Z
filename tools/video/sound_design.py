"""Deterministic original score and action sounds, separate from the approved voice.

The score is synthesized locally. Narration windows drive pre-ducking, avoiding
syllable-by-syllable volume pumping. All events use the composition timeline.
"""
from __future__ import annotations

from functools import lru_cache
import math

import numpy as np

SR = 48000
BPM = 88
SEED = 20261201
CHORDS = ((57,60,64,71),(53,57,60,67),(48,55,59,64),(55,59,62,69))


def smooth(x):
    x = np.clip(x, 0., 1.)
    return x*x*(3-2*x)


@lru_cache(maxsize=6)
def music_loop(mood='focus', sr=SR):
    """Sixteen bars, restrained electric-piano-like plucks and soft sine chords."""
    if mood not in {'curious','focus','resolve'}:
        raise ValueError(f'Unknown music mood: {mood}')
    beat_n = round(sr*60/BPM)
    n = beat_n*64
    out = np.zeros(n, dtype=np.float64)
    def place(at, tone):
        pos = round(at*beat_n)
        count = min(len(tone), n-pos)
        if count>0:
            out[pos:pos+count] += tone[:count]
    for bar in range(16):
        chord=CHORDS[bar%4]
        phrase=bar//4
        duration=4*beat_n
        t=np.arange(duration)/sr
        env=smooth(t/.35)*smooth((duration/sr-t)/.45)
        voicing=list(chord[:3])
        if phrase in (1,3):
            voicing[0]+=12
        pad=sum(np.sin(2*np.pi*(440*2**((m-69)/12))*t) for m in voicing)/3
        place(bar*4,pad*env*.13)
        if mood=='focus' and bar%2:
            continue
        motifs=(((.3,chord[2]),(2.5,chord[3])),((.5,chord[3]),(2.2,chord[1])),
                ((.3,chord[1]),),((.65,chord[2]),(2.75,chord[1])))
        pattern=motifs[phrase] if mood!='focus' else ((.5,chord[1 if phrase%2==0 else 2]),)
        for beat,note in pattern:
            if bar%4==3:
                note-=12
            t=np.arange(round(1.9*sr))/sr
            f=440*2**((note-69)/12)
            env=smooth(t/.012)*np.exp(-t/0.48)*smooth((1.9-t)/.15)
            tone=(np.sin(2*np.pi*f*t)+.18*np.sin(2*np.pi*2*f*t)+.05*np.sin(2*np.pi*3*f*t))*env
            place(bar*4+beat,tone*(.12 if mood=='resolve' else .085))
        if mood=='curious' and bar%2==0:
            t=np.arange(round(.22*sr))/sr
            tap=np.sin(2*np.pi*110*t)*np.exp(-t/.045)*smooth(t/.009)
            place(bar*4,tap*.035)
    # Tail is faded to zero; no discontinuity where the long phrase repeats.
    k=round(.15*sr)
    out[:k]*=smooth(np.linspace(0,1,k))
    out[-k:]*=smooth(np.linspace(1,0,k))
    out*=.16/max(float(np.sqrt(np.mean(out*out))),1e-12)
    out.setflags(write=False)
    return out


def speech_envelope(tl,n,sr=SR):
    envelope=np.zeros(n)
    for beat in tl['beats']:
        start,end=beat['start'],beat['start']+beat['vo_dur']
        a=max(0,round((start-.18)*sr))
        b=min(n,round((end+.50)*sr))
        if b<=a:
            continue
        times=np.arange(a,b)/sr
        env=smooth((times-(start-.18))/.14)*smooth((end+.50-times)/.50)
        envelope[a:b]=np.maximum(envelope[a:b],env)
    return envelope


def action_sound(name, sr=SR):
    rng=np.random.default_rng(SEED)
    dur={'sweep':.24,'mark':.11,'write':.65,'confirm':.18}[name]
    t=np.arange(round(dur*sr))/sr
    window=np.sin(np.pi*t/dur)**2
    if name in {'sweep','write'}:
        noise=rng.standard_normal(len(t))
        # Finite difference removes DC; smoothing takes the harsh edge off.
        noise=np.convolve(np.diff(noise,prepend=noise[0]),np.ones(5)/5,mode='same')
        tone=noise*window
        if name=='write':
            tone*=.35+.65*np.sin(2*np.pi*11*t)**2
    else:
        f=520 if name=='confirm' else 410
        tone=np.sin(2*np.pi*f*t)*np.exp(-t/.05)*window
    peak=max(float(np.max(np.abs(tone))),1e-12)
    return tone/peak*(.009 if name=='write' else .018)


def build(tl,voice,sr=SR):
    n=len(voice)
    music=np.zeros(n)
    sfx=np.zeros(n)
    moods=[]
    hits=[]
    previous=None
    for beat in tl['beats']:
        seg=beat['seg']
        mood='curious' if seg=='s00' else ('resolve' if seg==tl['beats'][-1]['seg'] else 'focus')
        a=max(0,round(beat['start']*sr))
        b=min(n,round(beat['end']*sr))
        loop=music_loop(mood,sr)
        music[a:b]=loop[np.arange(a,b)%len(loop)]
        if previous and previous!=seg:
            # A short transition cue ends at the chapter boundary.
            hits.append((max(0.,beat['start']-.24),'sweep'))
            k=min(round(.35*sr),b-a)
            prev_loop=music_loop(moods[-1]['mood'],sr)
            w=smooth(np.linspace(0,1,k))
            music[a:a+k]=prev_loop[np.arange(a,a+k)%len(prev_loop)]*(1-w)+music[a:a+k]*w
        if previous!=seg:
            moods.append({'start':beat['start'],'mood':mood})
        previous=seg
        for cue in beat.get('effect_cues',[]):
            if cue.get('sound'):
                hits.append((beat['start']+cue['second'],cue['sound']))
    env=speech_envelope(tl,n,sr)
    # Source loop RMS is .16; expressed as output dBFS targets for inspectability.
    level_db=-27+( -35 - (-27))*env
    for beat in tl['beats']:
        for cue in beat.get('effect_cues',[]):
            if not cue.get('quiet'):
                continue
            start=beat['start']+cue['second']
            a=max(0,round((start-.15)*sr))
            b=min(n,round((start+2.6)*sr))
            ts=np.arange(a,b)/sr
            amount=smooth((ts-start+.15)/.15)*smooth((start+2.6-ts)/.6)
            level_db[a:b]-=6*amount
    music*=10**(level_db/20)/.16
    active=env>.95
    vrms=float(np.sqrt(np.mean(voice[active]**2))) if active.any() else 0.
    mrms=float(np.sqrt(np.mean(music[active]**2))) if active.any() else 0.
    gain=min(1.,vrms/(max(mrms,1e-12)*10**(15/20)))
    music*=gain
    for at,name in hits:
        tone=action_sound(name,sr)
        a=round(at*sr)
        b=min(n,a+len(tone))
        if b>a:
            sfx[a:b]+=tone[:b-a]
    fade_in=min(n,round(.8*sr))
    fade_out=min(n,round(1.4*sr))
    music[:fade_in]*=smooth(np.linspace(0,1,fade_in))
    music[-fade_out:]*=smooth(np.linspace(1,0,fade_out))
    margin=20*math.log10(max(vrms,1e-12)/max(mrms*gain,1e-12))
    meta={'profile':'warm-notebook-v1','bpm':BPM,'seed':SEED,
          'source':'local procedural synthesis; no sampled recording',
          'speech_music_margin_db':round(margin,3),'music_gain_guard':gain,
          'moods':moods,'action_sounds':hits,'ducking':'timeline pre-duck 180 ms, release 500 ms',
          'voice_processing':'none; original approved voice at constant gain'}
    return music,sfx,meta
