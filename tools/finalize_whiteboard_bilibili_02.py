"""Reconcile the captured Bilibili CLI acceptance checks into a local receipt."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PKG=ROOT/'assets/whiteboard/reference-labs-02/review/publication/bilibili'
META=json.loads((PKG/'submission.json').read_text(encoding='utf-8'))
RESULT=json.loads((PKG/'upload-result.json').read_text(encoding='utf-8-sig'))
if RESULT != dict(bvid='BV1aS1hzuEuq',section_id='10874842',
                  video_sha256=META['video_sha256'],collection_added=True):
    raise ValueError('Upload result does not match the verified submission')

# Captured from biliup show and season sections after the archive became public.
receipt=dict(status='published_public_and_in_collection',published=True,bvid=RESULT['bvid'],
    title=META['title'],collection='小电讲电路',section='正片',section_id=10874842,
    archive_state='开放浏览',duration_seconds=61,tid=201,
    cover='http://i1.hdslb.com/bfs/archive/5fee3c702a2f902960c37c8c328a32cefbc1c627.jpg',
    video_sha256=META['video_sha256'],cover_sha256=META['cover_sha256'],
    review_receipt_sha256=META['review_receipt_sha256'],season_episode_order=2,
    platform_checks=['biliup show: title, public state, duration, and science category',
                     'biliup season sections: present in 正片 as episode 2'])
(PKG/'publication-result.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
readme=PKG/'submission.md'
text=readme.read_text(encoding='utf-8')
if '## 投稿回执' in text:
    text=text.split('## 投稿回执',1)[0].rstrip()+'\n'
text+=f"\n## 投稿回执\n\n- BVID：`{RESULT['bvid']}`\n- 状态：已开放浏览。\n- 合集/小节：小电讲电路 / 正片（第 2 条）。\n- 时长：61 秒。\n- B 站返回封面：`{receipt['cover']}`。\n- 验收回执：`publication-result.json`。\n"
readme.write_text(text,encoding='utf-8')
print(f"PASS: recorded {RESULT['bvid']} public in 小电讲电路 / 正片 (#2).")
