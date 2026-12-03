"""Submit an inspected official-editor replacement, with a single-attempt receipt."""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, UTC
import io
import json
from pathlib import Path
import time
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from PIL import Image, ImageChops, ImageStat

import common
from bilibili_submission import Publisher, claim_attempt, redact, sha, validate_package


def normalized(text):
    return text.replace('\r\n', '\n').rstrip('\n')


def cover_identity(url):
    return urlsplit('https:'+url if url.startswith('//') else url).path


def validated_payload(before, staged, approval, description):
    if staged['path'] != '/x/vu/web/edit':
        raise ValueError('Only an existing archive edit is permitted')
    archive=before['archive']
    if (archive['aid'] != approval['original_aid'] or
            archive['bvid'] != approval['original_bvid'] or
            len(before['videos']) != 1 or before['videos'][0]['cid'] != approval['original_cid']):
        raise ValueError('Original archive identity changed')
    payload=deepcopy(staged['payload'])
    if payload.get('aid') != archive['aid'] or payload.get('new_web_edit') != 1:
        raise ValueError('Replacement targets a different archive')
    for key in ('title','copyright','tid','tag','no_reprint'):
        if payload.get(key) != archive.get(key):
            raise ValueError(f'Unapproved metadata change: {key}')
    if cover_identity(payload['cover']) != cover_identity(archive['cover']):
        raise ValueError('Unapproved cover change')
    if normalized(payload['desc']) != normalized(description):
        raise ValueError('Description differs from the approved package')
    videos=payload.get('videos',[])
    if len(videos) != 1:
        raise ValueError('Replacement must contain one video, without appended parts')
    if (not videos[0].get('filename') or not videos[0].get('cid') or
            videos[0]['filename']==before['videos'][0]['filename'] or
            videos[0]['cid']==approval['original_cid']):
        raise ValueError('No new replacement source is staged')
    # The official uploader derives the part title from the new filename.
    videos[0]['title']=before['videos'][0]['title']
    videos[0]['desc']=before['videos'][0].get('desc','')
    return payload


def source_checks(creator, public, payload, approval, duration, season):
    arc=creator['archive']
    videos=creator.get('videos',[])
    expected=payload['videos'][0]
    return {
        'same_archive':arc['aid']==approval['original_aid'] and arc['bvid']==approval['original_bvid']
            and public['aid']==approval['original_aid'] and public['bvid']==approval['original_bvid'],
        'one_part':len(videos)==1 and len(public.get('pages',[]))==1,
        'creator_source':len(videos)==1 and videos[0].get('filename')==expected['filename']
            and videos[0].get('cid')==expected['cid'],
        'public_source':public.get('cid')==expected['cid'] and len(public.get('pages',[]))==1
            and public['pages'][0].get('cid')==expected['cid'],
        'public_duration':abs(public.get('duration',0)-duration)<2,
        'title':arc.get('title')==payload['title'] and public.get('title')==payload['title'],
        'description':normalized(arc.get('desc',''))==normalized(payload['desc']),
        'tags':set(arc.get('tag','').split(','))==set(payload['tag'].split(',')),
        'category':arc.get('tid')==payload['tid'],
        'cover':cover_identity(arc.get('cover',''))==cover_identity(payload['cover']),
        'collection':public.get('season_id')==season,
        'public_state':arc.get('state')==0 and public.get('state')==0,
    }


class Replacement:
    def __init__(self,args):
        self.args=args
        self.package=args.package.resolve()
        self.out=self.package.with_name(self.package.name+'-replacement')
        self.manifest=validate_package(self.package)
        self.approval=common.load_json(self.package/'approval.json')
        self.before=common.load_json(self.out/'before-creator.json')
        self.staged=common.load_json(self.out/'staged-edit.json')
        self.video=self.package/f"{self.manifest['slug']}-16x9.mp4"
        self.cover=self.package/'cover-16x9.jpg'
        self.record=common.load_json(self.package/'review-record.json')
        if (not self.approval['confirmed'] or self.record['files']['16x9']['failures'] or
                sha(self.video)!=self.approval['video_sha256']['16x9'] or
                sha(self.video)!=self.staged['video_sha256'] or
                sha(self.cover)!=self.approval['cover_sha256']['16x9']):
            raise ValueError('Staged source is not the approved media')
        self.payload=validated_payload(self.before,self.staged,self.approval,
            (self.package/'bilibili-description.txt').read_text(encoding='utf-8'))
        self.attempt=self.out/'submit-attempt.json'
        # Reuse existing credential redaction, HTTP and CLI implementations.
        self.client=Publisher.__new__(Publisher)
        self.client.args=args
        args.cookie=args.cookie.resolve()
        args.biliup=args.biliup.resolve()
        self.client.out=self.out
        self.client.login=json.loads(args.cookie.read_text(encoding='utf-8-sig'))
        cookies=self.client.login['cookie_info']['cookies']
        self.client.cookies='; '.join(f"{c['name']}={c['value']}" for c in cookies)
        self.client.secrets=[c['value'] for c in cookies if c['name']!='DedeUserID']+[
            v for v in self.client.login.get('token_info',{}).values() if isinstance(v,str)]
        self.client.csrf=next(c['value'] for c in cookies if c['name']=='bili_jct')

    def account(self):
        account=self.client.api('https://api.bilibili.com/x/space/myinfo')
        if account['mid']!=self.args.mid:
            raise RuntimeError('Logged-in account differs from the approved target')
        return {'mid':account['mid'],'name':account['name']}

    def creator(self):
        return self.client.api('https://member.bilibili.com/x/vupre/web/archive/view?'+
            urlencode({'aid':self.approval['original_aid']}))

    def public(self):
        return self.client.api('https://api.bilibili.com/x/web-interface/view?'+
            urlencode({'bvid':self.approval['original_bvid']}))

    def submit(self):
        if self.attempt.exists():
            raise RuntimeError('A submission was already attempted; use --verify, never submit blindly again')
        account=self.account()
        current=self.creator()
        # Review against fresh state to avoid overwriting intervening user edits.
        for key in ('title','desc','cover','tag','tid','copyright','no_reprint'):
            if current['archive'].get(key)!=self.before['archive'].get(key):
                raise RuntimeError(f'Remote metadata changed since inspection: {key}')
        if current['videos']!=self.before['videos']:
            raise RuntimeError('Remote video changed since inspection')
        public=self.public()
        if public['owner']['mid']!=self.args.mid or public.get('season_id')!=self.args.season:
            raise RuntimeError('Remote ownership or collection changed')
        common.save_json(self.out/'validated-edit.json',{'path':self.staged['path'],'payload':self.payload,
            'video_sha256':sha(self.video),'account':account})
        attempt={'state':'sending','started_at':datetime.now(UTC).isoformat(),
            'aid':self.approval['original_aid'],'bvid':self.approval['original_bvid'],
            'video_sha256':sha(self.video),'new_cid':self.payload['videos'][0]['cid'],
            'user_reply':self.approval['user_reply'],'submitted':None}
        claim_attempt(self.attempt,attempt)
        url='https://member.bilibili.com/x/vu/web/edit?'+urlencode({
            't':int(time.time()*1000),'csrf':self.client.csrf})
        try:
            response=self.client.api(url,self.payload)
        except Exception as exc:
            common.save_json(self.attempt,{**attempt,'state':'response-uncertain',
                'error':redact(str(exc),self.client.secrets)})
            raise
        common.save_json(self.out/'edit-response.json',{'code':0,'data':response})
        common.save_json(self.attempt,{**attempt,'state':'accepted','submitted':True,
            'accepted_at':datetime.now(UTC).isoformat()})
        print(json.dumps({'state':'accepted','bvid':attempt['bvid'],'new_cid':attempt['new_cid']},ensure_ascii=False),flush=True)
        return self.verify()

    def verify(self):
        attempt=common.load_json(self.attempt)
        if not attempt:
            raise RuntimeError('No submission attempt recorded')
        account=self.account()
        creator=self.creator()
        public=self.public()
        common.save_json(self.out/'after-creator.json',creator)
        common.save_json(self.out/'after-public.json',public)
        checks=source_checks(creator,public,self.payload,self.approval,self.record['duration'],self.args.season)
        collection=json.loads(self.client.cli(['season','sections',str(self.args.season),'--json']))
        common.save_json(self.out/'collection-readback.json',collection)
        def members(value):
            if isinstance(value,dict):
                if value.get('bvid')==self.approval['original_bvid']:
                    yield value
                for item in value.values():
                    yield from members(item)
            elif isinstance(value,list):
                for item in value:
                    yield from members(item)
        entries=list(members(collection))
        checks['section']=any(int(v.get('sectionId',v.get('section_id',0)))==self.args.section for v in entries)
        cover_url=creator['archive']['cover']
        with urlopen(Request(cover_url,headers={'User-Agent':'Mozilla/5.0','Referer':'https://www.bilibili.com/'}),timeout=30) as r:
            remote_bytes=r.read()
        with Image.open(io.BytesIO(remote_bytes)) as remote,Image.open(self.cover) as original:
            delta=sum(ImageStat.Stat(ImageChops.difference(original.convert('RGB').resize(
                remote.size,Image.Resampling.LANCZOS),remote.convert('RGB'))).mean)/3
            checks['approved_cover']=delta<18 and abs(remote.width/remote.height-16/9)<.02
        accepted=attempt.get('submitted') is True or checks['creator_source']
        live=accepted and all(checks.values())
        result={'bvid':self.approval['original_bvid'],'aid':self.approval['original_aid'],
            'account':account,'submitted':accepted,'public_replacement':live,
            'status':'replacement-live' if live else 'submitted-awaiting-platform-readback',
            'state':creator['archive'].get('state'),'state_desc':creator['archive'].get('state_desc'),
            'original_cid':self.approval['original_cid'],'new_cid':self.payload['videos'][0]['cid'],
            'public_cid':public.get('cid'),'public_duration':public.get('duration'),
            'video_sha256':sha(self.video),'cover_sha256':sha(self.cover),
            'cover_mean_pixel_difference':round(delta,4),'checks':checks,
            'collection_id':self.args.season,'section_id':self.args.section,
            'checked_at':datetime.now(UTC).isoformat()}
        common.save_json(self.out/'result.json',result)
        print(json.dumps(result,ensure_ascii=False),flush=True)
        return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package',type=Path,required=True)
    parser.add_argument('--cookie',type=Path,required=True)
    parser.add_argument('--biliup',type=Path,required=True)
    parser.add_argument('--mid',type=int,required=True)
    parser.add_argument('--season',type=int,required=True)
    parser.add_argument('--section',type=int,required=True)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--submit',action='store_true')
    mode.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    replacement=Replacement(args)
    try:
        replacement.submit() if args.submit else replacement.verify()
    except Exception as exc:
        print(redact(str(exc),replacement.client.secrets),flush=True)
        raise SystemExit(1) from None


if __name__=='__main__':
    main()
