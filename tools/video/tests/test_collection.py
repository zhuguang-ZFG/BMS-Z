from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import collection


def test_all_book_chapters_have_distinct_source_backed_inventory():
    course=collection.build()
    expected={'I':set(range(19)),'II':set(range(1,33))}
    ids=[]
    for v in course['volumes']:
        assert {c['number'] for c in v['chapters']}==expected[v['id']]
        assert v['appendices']
        for chapter in v['chapters']:
            assert (collection.ROOT/chapter['source']).is_file()
            assert chapter['sections']
            assert not chapter['completed_lessons']
            assert chapter['status']=='outline-pending'
            ids.extend(s['id'] for s in chapter['sections'])
    assert len(ids)==len(set(ids))
    assert course['existing_topic_candidates'][0]['target'] in ids


def test_code_fences_do_not_create_fictional_lessons(tmp_path):
    p=tmp_path/'chapter.md'
    p.write_text('## 1.1 Real\n```md\n## 1.2 Fake\n```\n## 1.3 Real too\n',encoding='utf-8')
    assert [r['number'] for r in collection.sections(p,'1','II')]==['1.1','1.3']


def test_published_topic_is_recorded_without_completing_its_chapter():
    course=collection.build()
    topic=course['existing_topic_candidates'][0]
    assert topic['status']=='published'
    assert topic['publication']['bvid']=='BV1RK1YzjE5o'
    assert topic['publication']['season_id']==9695566
    chapter=next(c for v in course['volumes'] for c in v['chapters'] if c['id']=='II-C32')
    assert chapter['completed_lessons']==[]
    assert chapter['status']=='outline-pending'


def test_shared_section_keeps_each_lesson_status_in_teaching_order():
    course = collection.build()
    # A later production update may list lesson four first and change either status.
    common = {'target': 'I-C00-S03', 'title': '分压器', 'review': 'review.html'}
    course['lesson_productions'] = [
        dict(common, id='I-C00-L04', slug='loaded', status='awaiting-content-review'),
        dict(common, id='I-C00-L03', slug='open', status='published', primary_section='0.3',
             publication={'url': 'test', 'season_title': '合集', 'section_title': '正片',
                          'collection_position': 3}),
    ]
    row, = (line for line in collection.markdown(course).splitlines()
            if line.startswith('| I-C00-S03 |'))
    assert row.split('|')[-2].strip() == '第3讲已发布、第4讲内容待审'


def test_ground_lesson_uses_the_current_delivery_stage():
    course = collection.build()
    lesson = next(item for item in course['lesson_productions']
                  if item['id'] == 'I-C00-L05')
    assert lesson['slug'] == 'I-C00-L05-reference-ground'
    assert lesson['target'] == 'I-C00-S04'
    assert lesson['review'].endswith('I-C00-L05-reference-ground-20261202/index.html')

    lesson.update(status='awaiting-topic-and-content-review', finished_video_approved=False)
    assert '第5讲选题与内容待审' in collection.markdown(course)
    lesson.update(status='awaiting-finished-video-review')
    assert '第5讲成片待审' in collection.markdown(course)
