"""Record the audited stock male draft for review; performs no publication."""
from __future__ import annotations

import hashlib

import common
import spec

SLUG='m04-precharge-gate-yunjian'
REV=common.ROOT/'tools/video/revisions'


def build():
    source=spec.load_spec(SLUG)
    work=common.EPISODES/SLUG
    folder=common.MEDIA/'review'/f'{SLUG}-20261201'
    record=common.load_json(folder/'review-record.json')
    browser=common.load_json(folder/'browser-check.json')
    if not browser or any(row.get('errors') or row.get('overflow') for row in browser):
        raise ValueError('Browser review checks missing or failed')
    checks=common.load_json(work/'voice-selection-check.json')
    if checks['voice']!='zm_yunjian' or len(checks['beats'])!=12 or not checks['content_unchanged']:
        raise ValueError('Narration identity check incomplete')
    asr=common.load_json(folder/'speech-asr-check.json')
    if len(asr['beats'])!=12:
        raise ValueError('Incomplete transcription inspection')
    reports={}
    for aspect in common.ASPECTS:
        video=common.OUT/f'{SLUG}-{aspect}.mp4'
        digest=hashlib.sha256(video.read_bytes()).hexdigest()
        audit=common.load_json(work/f'{SLUG}-{aspect}-audit.json')
        if audit['failures'] or audit['video_sha256']!=digest or record['files'][aspect]['sha256']!=digest:
            raise ValueError('Final audit failed or stale: '+aspect)
        reports[aspect]=audit
    mix=common.load_json(work/f'{SLUG}-mix.json')
    record.update(browser_check=browser,voice_selection_check=checks,
        voice_beat_gains_db=mix['voice_beat_gains_db'],sound_design=mix['sound_design'],
        review_status='awaiting-user-review',cloning=False,
        subjective_quality='User selected the stock voice; full episode listening remains pending.')
    common.save_json(folder/'review-record.json',record)
    state=common.load_json(REV/'m04-replacement-status.json')
    if state['remote_submission_sent']:
        raise ValueError('Publication state changed; do not overwrite')
    if state['replacement_candidate']!=SLUG:
        state['previous_candidate']={'slug':state['replacement_candidate'],
            'video_sha256':state.get('candidate_video_sha256'), 'review_path':state.get('review_path')}
    state.update(state='awaiting-yunjian-final-review',replacement_candidate=SLUG,
        latest_user_instruction='- B：云健',review_path=common.rel(folder/'index.html'),
        selected_voice_profile='tools/video/revisions/xiaodian-stock-male.json',
        candidate_video_sha256={a:r['video_sha256'] for a,r in reports.items()},
        next_action='Review the complete selected stock-male video, especially K1/K2 and numeric narration. Once confirmed, prepare same-archive replacement for BV1RK1YzjE5o; no submission has been sent.')
    common.save_json(REV/'m04-replacement-status.json',state)
    loud=reports['16x9']['output_loudness']
    qa=f'''# 预充专题云健版 QA

用户选择“- B：云健”。选定音色与试听语速 1.0 已用于整集 12 拍，旁白文字与事实保持一致。语音克隆保持禁用。

- 横竖版均为 5500 帧、30 fps，视频 183.333333 秒、音频 183.333 秒，采样率 48 kHz。
- 两版完整音画审计均通过：削波 0、黑帧/白帧/闪帧 0，编码后无新增孤立爆音候选。原始合成音的瞬态候选仍由实际听感判断，不能把诊断计数当作听感结论。
- 成片响度 {loud['lufs']:.2f} LUFS，真峰值 {loud['true_peak_dbtp']:.2f} dBTP。
- 笔绘按 30 Hz 检查，累计可见 45.4 秒，电路构图 10.4 秒；未发现多个笔尖或笔杆被镜头裁切。
- 五段配乐、27 个动作音效；语音活动期间人声/配乐 RMS 差 {mix['sound_design']['speech_music_margin_db']:.2f} dB。
- 两段高峰值旁白分别固定衰减 1 dB，其余波形不做段内动态处理；原始 WAV、语速、采样数和字幕对齐保持不变。
- 分镜、版面、混音、发布配置自检通过；100 项视频测试通过。新增回归覆盖抬笔裁切、时间轴音效验证、逐段固定增益与非法值拒绝。
- 1366/390 px 审阅页播放、重点跳转、互斥播放、链接与无横向溢出通过；已查看横竖实际抽帧。
- 全 12 段有离线 ASR 参考；同音字和 K1/K2 仍可能误识别。字幕保留批准的技术原文，不把 ASR 当成人工逐字听校。

审阅页：`{common.rel(folder/'index.html')}`。
建议关注 32.4 秒笔绘、46.5 秒 K1/K2、76.9 秒电流与功率、97.2 秒时间常数。

整集男声新文件尚未获最终确认，也未提交 B 站换源。旧视频和审核回执保留，目标为 BV1RK1YzjE5o。

横版 SHA256：`{reports['16x9']['video_sha256']}`。

竖版 SHA256：`{reports['9x16']['video_sha256']}`。
'''
    (REV/f'{SLUG}.QA.md').write_text(qa,encoding='utf-8')
    print(folder/'index.html')
    print('Audited draft recorded; publication unchanged.')


if __name__=='__main__':
    build()
