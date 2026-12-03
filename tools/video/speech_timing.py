"""Recover SAPI word times, accepting them only when the reproduced PCM matches.

The already approved recording remains the audio source. No network or ASR is used.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import wave
from pathlib import Path

import numpy as np

import common
import narrate
import spec

SCRIPT = r'''
param([string]$InputPath, [string]$OutputPath, [string]$VoiceName, [string]$EventsPath)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
Add-Type -ReferencedAssemblies System.Speech -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Speech.Synthesis;
public class WordTime {
    public int index;
    public int length;
    public double second;
    public string text;
}
public class TimedSpeech {
    public static WordTime[] Run(string text, string path, string voice, int sampleRate) {
        var rows = new List<WordTime>();
        using (var synth = new SpeechSynthesizer()) {
            synth.SelectVoice(voice);
            synth.Rate = 1;
            synth.SpeakProgress += (sender, e) => {
                lock(rows) { rows.Add(new WordTime {
                    index=e.CharacterPosition, length=e.CharacterCount,
                    second=e.AudioPosition.TotalSeconds, text=e.Text }); }
            };
            if (sampleRate == 0) synth.SetOutputToWaveFile(path);
            else synth.SetOutputToWaveFile(path, new System.Speech.AudioFormat.SpeechAudioFormatInfo(
                sampleRate, System.Speech.AudioFormat.AudioBitsPerSample.Sixteen,
                System.Speech.AudioFormat.AudioChannel.Mono));
            synth.Speak(text);
        }
        lock(rows) { return rows.ToArray(); }
    }
}
'@
$text = [IO.File]::ReadAllText($InputPath, [Text.Encoding]::UTF8)
$nativeRate = 16000
$defaultRows = [TimedSpeech]::Run($text, $OutputPath, $VoiceName, 0)
$nativeRows = [TimedSpeech]::Run($text, ($OutputPath + '.native.wav'), $VoiceName, $nativeRate)
$json = ConvertTo-Json -InputObject @{ defaultRows=@($defaultRows); nativeRows=@($nativeRows); nativeRate=$nativeRate } -Depth 5
[IO.File]::WriteAllText($EventsPath, $json, (New-Object Text.UTF8Encoding($false)))
'''


def record(beat: dict, rate: str, folder: Path) -> dict:
    role = beat.get('voice', 'teacher')
    key = common.voice_cache_key(beat['vo'], role, rate, 'sapi')
    original = common.TTS / f'{key}.wav'
    if not original.exists():
        raise FileNotFoundError(f'Record narration first: {original}')
    fingerprint = hashlib.sha256(original.read_bytes()).hexdigest()
    target = original.with_suffix('.timing.json')
    existing = common.load_json(target, {})
    if (existing.get('wav_sha256') == fingerprint and existing.get('text') == beat['vo']
            and existing.get('timing_version') == 2):
        return existing
    folder.mkdir(parents=True, exist_ok=True)
    script, text = folder/'timing.ps1', folder/'voice.txt'
    raw, wav, events = folder/'raw.wav', folder/'normalized.wav', folder/'events.json'
    script.write_text(SCRIPT, encoding='utf-8-sig')
    text.write_text(beat['vo'], encoding='utf-8')
    run = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                          '-File', str(script), str(text), str(raw),
                          common.SAPI_NAMES[role], str(events)],
                         capture_output=True, text=True, encoding='utf-8', errors='replace')
    if run.returncode:
        raise RuntimeError(run.stderr[-2000:])
    narrate.to_wav(raw, wav)
    untrimmed, sr = common.read_wav(wav)
    active = np.flatnonzero(np.max(np.abs(untrimmed), axis=1) > .02*np.max(np.abs(untrimmed)))
    lead_trim = max(0, int(active[0])-int(.010*sr))/sr
    common.trim_silence(wav)
    reproduced, _ = common.read_wav(wav)
    approved, _ = common.read_wav(original)
    if reproduced.shape != approved.shape or not np.array_equal(reproduced, approved):
        raise ValueError('SAPI timing reproduction differs from approved PCM; refusing alignment')
    event_data = json.loads(events.read_text(encoding='utf-8'))
    # This legacy System.Speech path computes default-output event seconds at
    # 16 kHz even when the WAV contains 22050 Hz audio. Cross-check the corrected
    # events against an explicit 16 kHz synthesis, never stretch the recording.
    native_wav = folder/'native-normalized.wav'
    narrate.to_wav(Path(str(raw)+'.native.wav'), native_wav)
    native, _ = common.read_wav(native_wav)
    with wave.open(str(raw)) as w:
        output_rate=w.getframerate()
    rows = event_data['defaultRows']
    reference = event_data['nativeRows']
    if len(rows) != len(reference) or abs(len(native)-len(untrimmed))/sr > .030:
        raise ValueError('Explicit-format synthesis duration/event count differs')
    errors=[]
    for row,check in zip(rows,reference,strict=True):
        if (row['index'],row['length'],row['text']) != (check['index'],check['length'],check['text']):
            raise ValueError('Explicit-format synthesis word sequence differs')
        row['second'] *= 16000/output_rate
        errors.append(abs(row['second']-check['second']))
    if max(errors) > .030:
        raise ValueError(f'Corrected event times disagree with explicit-format synthesis: {max(errors)}')
    if not rows:
        raise ValueError('SAPI returned no word events')
    for row in rows:
        row['second'] = max(0., round(row['second']-lead_trim, 6))
        if beat['vo'][row['index']:row['index']+row['length']] != row['text']:
            raise ValueError(f'Word offset mismatch: {row}')
    if any(a['second'] > b['second'] for a,b in zip(rows,rows[1:], strict=False)) or rows[-1]['second'] >= len(approved)/sr:
        raise ValueError('Word events are outside the approved recording')
    result = {'engine':'sapi', 'text':beat['vo'], 'wav_sha256':fingerprint,
              'timing_version':2,'native_rate':event_data['nativeRate'],
              'explicit_format_max_error_seconds':max(errors),
              'pcm_identical':True, 'lead_trim_seconds':lead_trim,
              'seconds':len(approved)/sr, 'words':rows}
    common.save_json(target, result)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--episode', required=True)
    args = ap.parse_args()
    source = spec.load_spec(args.episode)
    folder = common.EPISODES/source['slug']/'speech-timing'
    for seg, beat, idx in spec.beats(source):
        result = record(beat, beat.get('rate',source.get('rate','+6%')), folder)
        print(f"{spec.beat_id(seg,beat,idx)}: {len(result['words'])} word events / "
              f"{result['seconds']:.3f} s / PCM identical", flush=True)


if __name__ == '__main__':
    main()
