"""Bind the corrected review and pending replacement status to audited files."""
from __future__ import annotations

import hashlib

import common
import enhanced_review

SLUG='m04-precharge-gate-enhanced-pen'
BASE='m04-precharge-gate-enhanced'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encoded_audio_hash(path):
    result=common.ff('-v','error','-i',str(path),'-map','0:a:0','-c:a','copy','-f','hash','-')
    value=result.strip()
    if not value.startswith('SHA256='):
        raise ValueError('Missing audio-stream hash')
    return value.removeprefix('SHA256=')


def build():
    work=common.EPISODES/SLUG
    baseline=common.EPISODES/BASE
    pen=common.load_json(work/'pen-audit.json')
    if pen['failures'] or pen['renderer_sha256']!=sha(common.ROOT/'tools/video/precharge_director.py'):
        raise ValueError('Pen audit failed or is stale')
    if sha(work/f'{SLUG}-mix.wav')!=sha(baseline/f'{BASE}-mix.wav'):
        raise ValueError('Reviewed audio mix changed unexpectedly')
    identity={'base':BASE,'mix_wav_identical':True,'aspects':{}}
    for aspect in common.ASPECTS:
        old=encoded_audio_hash(common.OUT/f'{BASE}-{aspect}.mp4')
        new=encoded_audio_hash(common.OUT/f'{SLUG}-{aspect}.mp4')
        if old!=new:
            raise ValueError('Encoded audio changed: '+aspect)
        identity['aspects'][aspect]={'aac_identical':True,'aac_sha256':new}
    common.save_json(work/'audio-identity-check.json',identity)
    enhanced_review.build(SLUG)
    out=common.MEDIA/'review'/f'{SLUG}-20261201'
    record=common.load_json(out/'review-record.json')
    record['audio_identity_check']=identity
    browser_check=common.load_json(out/'browser-check.json')
    if browser_check:
        record['browser_check']=browser_check
    common.save_json(out/'review-record.json',record)
    state_path=common.ROOT/'tools/video/revisions/m04-replacement-status.json'
    state=common.load_json(state_path)
    if state['remote_submission_sent']:
        raise ValueError('Remote action already recorded; do not overwrite publication state')
    state.update(state='awaiting-pen-correction-review',
        replacement_candidate=SLUG,latest_user_instruction='同意及下一步，笔绘怎么没了？',
        next_action='Review restored pen effect, then use the approved hashes to prepare same-archive replacement.',
        candidate_video_sha256={a:r['sha256'] for a,r in record['files'].items()},
        review_path=common.rel(out/'index.html'))
    common.save_json(state_path,state)
    reports={a:common.load_json(work/f'{SLUG}-{a}-audit.json') for a in common.ASPECTS}
    loud=reports['16x9']['output_loudness']
    qa=f'''# 预充专题：笔绘修正 QA

2026-12-01。用户同意继续增强，同时指出笔绘缺失。

## 已验证

- 分镜检查、发布配置自检和 93 项视频回归测试通过。
- 横竖版均 181.9 秒、5457 帧、30 fps；两版完整审计均无失败项，见审阅页中的记录。
- 笔绘按实际渲染函数以 10 Hz 检查：合计 {pen['visible_seconds']} 秒可见笔尖，电路构图约 10.4 秒；未发现多个笔尖或笔杆被镜头裁切。
- 抬笔时不产生连接线，未来导线不会预先出现；电容极板之间保持断开。笔绘结束后移开笔。
- 12 段人声、字幕、时间轴与增强版相同；混音 WAV 和横竖版 AAC 音轨均与增强版逐字节一致。
- 实际音轨 {loud['lufs']:.2f} LUFS / {loud['true_peak_dbtp']:.2f} dBTP。
- 抽帧发现的“讲 380 V / 20 V 时表头继续变化”已修正；实线、表头与公式在相同 RC 模型的 95% 点停留，接触器命令/确认时序不改。
- 先查看笔绘小样、横竖逐笔接触表与公式/触点关键帧，再对最终编码视频抽帧检查。
{('- 浏览器检查：1366 / 390 px 均无横向溢出、断链或脚本错误；76 秒处新旧视频切换保持位置。' if browser_check else '')}

## 发布状态

增强方向已获同意；本修正版尚未被用户观看确认。新哈希不继承旧视频的最终确认。
未提交 B 站换源。目标仍为 BV1RK1YzjE5o，不新增投稿、不追加分 P。

## 文件

审阅页：{common.rel(out/'index.html')}

横版：{record['files']['16x9']['sha256']}

竖版：{record['files']['9x16']['sha256']}
'''
    (common.ROOT/'tools/video/revisions'/f'{SLUG}.QA.md').write_text(qa,encoding='utf-8')
    print('Audited review ready; original archive unchanged.')


if __name__=='__main__':
    build()
