"""Write a compact listening copy and check the decoded audio against the lesson timeline."""
import argparse
import hashlib

import numpy as np

import assemble
import audit
import common
import spec


def build(slug):
    source = common.load_json(spec.find_spec(slug))
    folder = (common.ROOT / source['delivery']['review_path']).parent
    work = common.EPISODES / slug
    timeline = spec.timeline(slug)
    _, mix = assemble.mix(slug)
    path = folder / 'episode-audio.m4a'
    scratch = folder / 'episode-audio-next.m4a'
    gain = assemble.master_gain_db(slug)
    common.ff('-loglevel','error','-i',str(work/(slug+'-mix.wav')),'-af',f'volume={gain}dB',
              '-c:a','aac','-b:a','192k','-ac','2','-ar','48000','-movflags','+faststart',str(scratch))
    loudness = assemble.measure_output_loudness(scratch)
    issues, decoded = audit.audit_audio(scratch,slug)
    low, high = assemble.OUTPUT_LUFS_RANGE
    if not low <= loudness['lufs'] <= high or loudness['true_peak_dbtp'] > assemble.OUTPUT_TRUE_PEAK_MAX_DBTP:
        issues.append(f'Listening copy outside delivery targets: {loudness}')
    raw, rate = common.read_wav(folder / source['delivery']['narration_review_file'])
    dry_clipped = int(np.count_nonzero(np.abs(raw) >= .999))
    subtitles = (folder / 'episode.srt').read_text(encoding='utf-8')
    if issues or dry_clipped or rate != 48000 or subtitles != spec.srt(timeline):
        raise ValueError((issues, dry_clipped, rate, 'Verify current captions and audio'))
    scratch.replace(path)
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream,'sha256').hexdigest()
    report = {'slug':slug,'voice':source['delivery']['voice'],'speed':float(source['delivery']['voice_rate']),
              'cloning':False,'total_seconds':timeline['duration'],
              'voice_seconds':common.load_json(work/'narrate.json')['vo_seconds'],
              'beats':len(timeline['beats']),'subtitle_cues':len(subtitles.strip().split('\n\n')),
              'answer_pause_seconds':sum(b['hold'] for b in timeline['beats']),
              'dry_clipped_samples':dry_clipped,'aac_audio_stats':decoded,'output_loudness':loudness,
              'master_gain_db':gain,'music_margin_db':mix['sound_design']['speech_music_margin_db'],
              'aac_sha256':digest}
    common.save_json(folder/'audio-checks.json',report)
    print({key:report[key] for key in ('total_seconds','subtitle_cues','output_loudness','music_margin_db','dry_clipped_samples')})


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--slug',required=True)
    build(parser.parse_args().slug)
