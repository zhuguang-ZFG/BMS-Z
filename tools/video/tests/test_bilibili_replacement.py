import sys
from copy import deepcopy
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from bilibili_replacement import validated_payload, source_checks


@pytest.fixture
def edit():
    archive={'aid':123,'bvid':'BVoriginal','title':'Title','copyright':1,'tid':201,
        'tag':'education','no_reprint':1,'cover':'http://img.test/approved.jpg','desc':'old','state':0}
    before={'archive':archive,'videos':[{'filename':'old-source','cid':11,'title':'Original part','desc':''}]}
    payload={**archive,'desc':'new\nchapters','new_web_edit':1,'cover':'//img.test/approved.jpg',
        'videos':[{'filename':'new-source','cid':22,'title':'temporary-upload-name','desc':''}]}
    staged={'path':'/x/vu/web/edit','payload':payload}
    approval={'original_aid':123,'original_bvid':'BVoriginal','original_cid':11}
    return before,staged,approval


def test_preserves_part_title_without_changing_capture(edit):
    before,staged,approval=edit
    result=validated_payload(before,staged,approval,'new\nchapters\n')
    assert result['videos'][0]['title']=='Original part'
    assert staged['payload']['videos'][0]['title']=='temporary-upload-name'


@pytest.mark.parametrize('change',[
    lambda s:s.update(path='/x/vu/web/add'),
    lambda s:s['payload'].update(aid=999),
    lambda s:s['payload']['videos'].append({'cid':11,'filename':'old-source'}),
    lambda s:s['payload']['videos'][0].update(filename='old-source'),
    lambda s:s['payload']['videos'][0].update(cid=11),
    lambda s:s['payload'].update(title='Unapproved title'),
    lambda s:s['payload'].update(cover='https://img.test/wrong.jpg'),
    lambda s:s['payload'].update(desc='truncated'),
])
def test_rejects_new_posts_appends_and_unapproved_edits(edit,change):
    before,staged,approval=edit
    change(staged)
    with pytest.raises(ValueError):
        validated_payload(before,staged,approval,'new\nchapters')


def test_old_public_video_cannot_be_reported_as_replacement_live(edit):
    before,staged,approval=edit
    payload=validated_payload(before,staged,approval,'new\nchapters')
    creator={'archive':deepcopy(payload),'videos':payload['videos']}
    public={**before['archive'],'cid':11,'duration':191,'pages':[{'cid':11}],'season_id':42}
    checks=source_checks(creator,public,payload,approval,183.333,42)
    assert checks['creator_source'] and checks['public_state']
    assert not checks['public_source'] and not checks['public_duration']
    public.update(cid=22,duration=183,pages=[{'cid':22}])
    assert all(source_checks(creator,public,payload,approval,183.333,42).values())
