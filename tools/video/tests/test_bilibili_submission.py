import hashlib
import json
import sys
import io
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bilibili_submission as submission


def test_package_validation_rejects_modified_media(tmp_path):
    media=tmp_path/'video.mp4'
    media.write_bytes(b'approved video')
    manifest={'files':{'video.mp4':{'bytes':media.stat().st_size,'sha256':hashlib.sha256(media.read_bytes()).hexdigest()}}}
    (tmp_path/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
    submission.validate_package(tmp_path)
    media.write_bytes(b'edited video')
    with pytest.raises(ValueError,match='changed'):
        submission.validate_package(tmp_path)


def test_package_validation_does_not_follow_parent_paths(tmp_path):
    (tmp_path/'manifest.json').write_text(json.dumps({'files':{'../secret':{'sha256':'x','bytes':0}}}),encoding='utf-8')
    with pytest.raises(ValueError,match='outside'):
        submission.validate_package(tmp_path)


def test_attempt_receipt_blocks_retry_even_before_bvid_arrives(tmp_path):
    receipt=tmp_path/'upload-attempt.json'
    submission.claim_attempt(receipt,{'title':'approved'})
    with pytest.raises(FileExistsError):
        submission.claim_attempt(receipt,{'title':'approved'})


def test_redaction_removes_tokens_and_cookies_from_logs():
    raw='url?access_key=TOKEN&csrf=CSRF; SESSDATA=SECRET'
    clean=submission.redact(raw,['TOKEN','CSRF','SECRET'])
    assert 'TOKEN' not in clean and 'CSRF' not in clean and 'SECRET' not in clean


def test_error_output_is_safe_for_legacy_windows_console():
    assert submission.console_safe('请求 '+chr(0x2574)+'失败') == r'\u8bf7\u6c42 \u2574\u5931\u8d25'


@pytest.fixture
def published_archive(tmp_path, monkeypatch):
    publisher=submission.Publisher.__new__(submission.Publisher)
    publisher.args=SimpleNamespace(mid=42,tid=201,season=10,section=20)
    publisher.out=tmp_path
    publisher.attempt=tmp_path/'upload-attempt.json'
    publisher.result=tmp_path/'publication-result.json'
    publisher.attempt.write_text(json.dumps({'bvid':'BV1RK1YzjE5o'}),encoding='utf-8')
    publisher.video=tmp_path/'approved.mp4'
    publisher.video.write_bytes(b'approved')
    publisher.cover=tmp_path/'cover.png'
    Image.new('RGB',(160,90),'white').save(publisher.cover)
    publisher.title='Approved title'
    publisher.desc='Full introduction\n'+'x'*300+'\nFinal chapter\n'
    publisher.tags=['education']
    publisher.login={'token_info':{'access_token':'test-token'}}
    archive={'bvid':'BV1RK1YzjE5o','aid':123,'title':publisher.title,
             'desc':publisher.desc.rstrip('\n'),'tag':'education','tid':201,
             'state':0,'state_desc':'开放浏览','cover':'https://example.test/cover.png'}
    calls=[]
    def api(url,data=None):
        calls.append(url)
        if url.endswith('/myinfo'):
            return {'mid':42}
        item=dict(archive)
        if '/x/client/' in url:
            item['desc']=publisher.desc[:250]
        return {'archive':item,'videos':[{'cid':99,'duration':191}]}
    monkeypatch.setattr(publisher,'api',api)
    monkeypatch.setattr(publisher,'cli',lambda argv: json.dumps([{'bvid':'BV1RK1YzjE5o','sectionId':20}]))
    monkeypatch.setattr(submission,'urlopen',lambda *args,**kwargs: io.BytesIO(publisher.cover.read_bytes()))
    return publisher,archive,calls


def test_verify_uses_full_description_and_accepts_removed_final_newline(published_archive):
    publisher,archive,calls=published_archive
    result=publisher.verify()
    assert result['metadata_checks']['description']
    assert result['public'] and result['collection_added']
    assert any('/x/vupre/web/archive/view?' in url for url in calls)


def test_verify_rejects_real_truncation_without_adding_to_collection(published_archive,monkeypatch):
    publisher,archive,calls=published_archive
    archive['desc']=publisher.desc[:250]
    def unexpected_cli(argv):
        pytest.fail('Collection must not change while metadata is incomplete')
    monkeypatch.setattr(publisher,'cli',unexpected_cli)
    with pytest.raises(RuntimeError,match='metadata read-back'):
        publisher.verify()


def test_verify_preserves_meaningful_internal_line_breaks(published_archive):
    publisher,archive,calls=published_archive
    archive['desc']=publisher.desc.replace('\n',' ')
    with pytest.raises(RuntimeError,match='metadata read-back'):
        publisher.verify()


def test_verify_defers_collection_add_until_archive_is_public(published_archive,monkeypatch):
    publisher,archive,_=published_archive
    archive['state']=-30
    calls=[]
    def cli(argv):
        calls.append(argv)
        assert argv==['season','sections','10','--json']
        return json.dumps({'sections':[{'episodes':[]}]})
    monkeypatch.setattr(publisher,'cli',cli)
    result=publisher.verify()
    assert not result['public']
    assert not result['collection_added']
    assert result['collection_pending']
    assert result['collection_entries']==[]
    assert calls==[['season','sections','10','--json']]
    saved=json.loads(publisher.result.read_text(encoding='utf-8'))
    assert saved['collection_pending'] and saved['state']==-30


def test_delivery_preserves_approved_snapshot_after_submission(tmp_path,monkeypatch):
    import precharge_delivery
    package=tmp_path/'approved-package'
    package.mkdir()
    approval=package/'approval.json'
    approval.write_text('{"user_confirmation":"approved before upload"}',encoding='utf-8')
    out=tmp_path/'approved-package-submission'
    out.mkdir()
    (out/'upload-attempt.json').write_text('{"bvid":"BV1RK1YzjE5o"}',encoding='utf-8')
    monkeypatch.setattr(precharge_delivery,'PACKAGE',package)
    monkeypatch.setattr(precharge_delivery,'REVIEW',tmp_path/'missing-review')
    monkeypatch.setattr(sys,'argv',['precharge_delivery.py','--approval','later confirmation'])
    with pytest.raises(RuntimeError,match='submission attempt already exists'):
        precharge_delivery.main()
    assert json.loads(approval.read_text(encoding='utf-8'))=={'user_confirmation':'approved before upload'}
