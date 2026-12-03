"""Submit an approved local package via pinned biliup, then verify its receipt.

Credentials stay in the specified local file. An attempt file prevents duplicate
uploads after timeouts; --verify resumes without sending the video again.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import subprocess
from datetime import datetime, UTC
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from PIL import Image, ImageChops, ImageStat

import common


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_package(package):
    package=package.resolve()
    manifest=json.loads((package/'manifest.json').read_text(encoding='utf-8'))
    for name,record in manifest['files'].items():
        file=(package/name).resolve()
        if not file.is_relative_to(package):
            raise ValueError('Manifest path is outside the package')
        if not file.is_file() or file.stat().st_size!=record['bytes'] or sha(file)!=record['sha256']:
            raise ValueError(f'Package file changed: {name}')
    return manifest


def claim_attempt(path,record):
    with path.open('x',encoding='utf-8') as f:
        json.dump(record,f,ensure_ascii=False,indent=2)


def redact(text,secrets):
    for secret in sorted((s for s in secrets if s),key=len,reverse=True):
        text=text.replace(secret,'[redacted]')
    text=re.sub(r'(?i)(access_key|access_token|csrf|SESSDATA)=([^&\s;]+)',r'\1=[redacted]',text)
    return text


def console_safe(text):
    return text.encode('ascii','backslashreplace').decode('ascii')


class Publisher:
    def __init__(self,args):
        args.cookie=args.cookie.resolve()
        args.biliup=args.biliup.resolve()
        self.args=args
        self.package=args.package.resolve()
        self.out=self.package.with_name(self.package.name+'-submission')
        self.out.mkdir(parents=True,exist_ok=True)
        self.attempt=self.out/'upload-attempt.json'
        self.result=self.out/'publication-result.json'
        self.manifest=validate_package(self.package)
        self.login=json.loads(args.cookie.read_text(encoding='utf-8-sig'))
        cookies=self.login['cookie_info']['cookies']
        self.cookies='; '.join(f"{c['name']}={c['value']}" for c in cookies)
        self.secrets=[c['value'] for c in cookies if c['name']!='DedeUserID']+[v for v in self.login.get('token_info',{}).values() if isinstance(v,str)]
        self.csrf=next(c['value'] for c in cookies if c['name']=='bili_jct')
        self.title=(self.package/'bilibili-title.txt').read_text(encoding='utf-8').strip()
        self.desc=(self.package/'bilibili-description.txt').read_text(encoding='utf-8')
        self.tags=(self.package/'bilibili-tags.txt').read_text(encoding='utf-8').strip().split('，')
        self.slug=self.manifest['slug']
        self.video=self.package/f'{self.slug}-16x9.mp4'
        self.cover=self.package/'cover-16x9.jpg'
        approval=json.loads((self.package/'approval.json').read_text(encoding='utf-8'))
        audit=json.loads((self.package/'quality-audit.json').read_text(encoding='utf-8'))['16x9']
        if (sha(self.video)!=approval['video_sha256']['16x9'] or
            sha(self.cover)!=approval['cover_sha256']['16x9'] or
            audit['failures'] or audit['video_sha256']!=sha(self.video)):
            raise ValueError('Approved video, cover and audit do not agree')

    def api(self,url,data=None):
        headers={'Cookie':self.cookies,'User-Agent':'Mozilla/5.0',
                 'Referer':'https://member.bilibili.com/','Origin':'https://member.bilibili.com',
                 'Content-Type':'application/json; charset=utf-8'}
        try:
            with urlopen(Request(url,data=None if data is None else json.dumps(data,ensure_ascii=False).encode('utf-8'),headers=headers),timeout=40) as r:
                result=json.load(r)
        except Exception as exc:
            raise RuntimeError(redact(str(exc),self.secrets)) from None
        if result.get('code')!=0:
            raise RuntimeError(f"API code {result.get('code')}: {result.get('message')}")
        return result.get('data')

    def cli(self,argv,*,upload=False):
        level='info' if upload else 'error'
        process=subprocess.run([str(self.args.biliup),'-u',str(self.args.cookie),'--rust-log',level,*argv],
            cwd=self.out,capture_output=True,timeout=1200 if upload else 90)
        stdout=process.stdout.decode('utf-8',errors='replace')
        output=redact(stdout+'\n'+process.stderr.decode('utf-8',errors='replace'),self.secrets)
        if upload:
            (self.out/'upload-log.txt').write_text(output,encoding='utf-8')
        if process.returncode:
            raise RuntimeError(f'biliup exit {process.returncode}: {output[-4000:]}')
        # Parse JSON before log redaction: replacing a numeric cookie value in a
        # JSON number can invalidate the structure. Only sanitized logs are persisted.
        return output if upload else stdout

    def preflight(self):
        account=self.api('https://api.bilibili.com/x/space/myinfo')
        if account['mid']!=self.args.mid:
            raise RuntimeError('Logged-in account differs from the approved target')
        categories=self.api('https://member.bilibili.com/x/vupre/web/archive/pre')['typelist']
        category=next(({'parent':p['name'],'id':c['id'],'name':c['name']} for p in categories for c in p.get('children',[]) if c['id']==self.args.tid),None)
        if not category:
            raise RuntimeError('Target category is absent from current account options')
        seasons=json.loads(self.cli(['season','list','--json']))
        season=next((s for s in seasons if s['season']['id']==self.args.season),None)
        if not season or not any(s['id']==self.args.section for s in season['sections']['sections']):
            raise RuntimeError('Target collection/section not owned by this account')
        section=next(s for s in season['sections']['sections'] if s['id']==self.args.section)
        report={'mid':account['mid'],'account':account['name'],'title':self.title,'category':category,
                'season_id':self.args.season,'season_title':season['season']['title'],
                'section_id':self.args.section,'section_title':section['title'],
                'video_sha256':sha(self.video),'cover_sha256':sha(self.cover),'checked_at':datetime.now(UTC).isoformat()}
        common.save_json(self.out/'preflight.json',report)
        return report

    def submit(self):
        report=self.preflight()
        if self.attempt.exists():
            raise RuntimeError('An upload attempt already exists; use --verify and never upload again blindly')
        archives=self.cli(['list'])
        matches=[line for line in archives.splitlines() if self.title in line]
        if matches:
            raise RuntimeError('An archive with this title already exists: '+matches[0])
        print(json.dumps({'preflight':report,'state':'uploading'},ensure_ascii=False),flush=True)
        claim_attempt(self.attempt,{**report,'started_at':datetime.now(UTC).isoformat(),
            'authorization':'User: 继续下一步, following approval of the final video and publishing package',
            'state':'started','bvid':None})
        output=self.cli(['upload',str(self.video),'--submit','web','--copyright','1',
            '--tid',str(self.args.tid),'--title',self.title,'--desc',self.desc,
            '--tag',','.join(self.tags),'--cover',str(self.cover),'--no-reprint','1'],upload=True)
        ids=set(re.findall(r'BV[0-9A-Za-z]{10}',output))
        if len(ids)!=1:
            raise RuntimeError('Upload returned without one unique BV ID; inspect the attempt before resuming')
        bvid=ids.pop()
        record={**json.loads(self.attempt.read_text(encoding='utf-8')),'state':'submitted','bvid':bvid}
        common.save_json(self.attempt,record)
        print(json.dumps({'bvid':bvid,'state':'submitted'},ensure_ascii=False),flush=True)
        return self.verify()

    def verify(self):
        attempt=common.load_json(self.attempt)
        if not attempt or not attempt.get('bvid'):
            raise RuntimeError('No submitted BV ID recorded; check upload log and remote archives without re-uploading')
        bvid=attempt['bvid']
        account=self.api('https://api.bilibili.com/x/space/myinfo')
        if account['mid']!=self.args.mid:
            raise RuntimeError('Account changed')
        query=urlencode({'bvid':bvid,'access_key':self.login['token_info']['access_token']})
        client=self.api('https://member.bilibili.com/x/client/archive/view?'+query)
        if client['archive']['bvid']!=bvid:
            raise RuntimeError('Remote archive identity does not match this submission')
        # The client API returns only the first 250 description characters.
        # Creator web returns the full stored text, trimming its final newline.
        query=urlencode({'aid':client['archive']['aid']})
        data=self.api('https://member.bilibili.com/x/vupre/web/archive/view?'+query)
        archive=data['archive']
        videos=data['videos']
        if archive['bvid']!=bvid or archive['title']!=self.title or len(videos)!=1:
            raise RuntimeError('Remote archive identity does not match this submission')
        description=archive.get('desc','')
        checks={'title':archive['title']==self.title,
                'description':description.replace('\r\n','\n').rstrip('\n')==self.desc.replace('\r\n','\n').rstrip('\n'),
                'tags':set(archive.get('tag','').split(','))==set(self.tags),'category':archive.get('tid')==self.args.tid}
        common.save_json(self.out/'metadata-readback.json',{
            'bvid':bvid,'description':description,'expected_description_characters':len(self.desc),
            'description_source':'x/vupre/web/archive/view',
            'description_comparison':'line endings normalized; terminal newlines ignored',
            'client_description_characters':len(client['archive'].get('desc','')),
            'actual_description_characters':len(archive.get('desc','')),
            'description_is_prefix':self.desc.startswith(archive.get('desc','')),
            'videos':[{'cid':v.get('cid'),'duration':v.get('duration'),'title':v.get('title')} for v in videos]})
        url=archive.get('cover','')
        if not url.startswith(('https://','http://')):
            raise RuntimeError('No platform cover')
        with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0','Referer':'https://www.bilibili.com/'}),timeout=30) as r:
            cover_bytes=r.read()
        with Image.open(io.BytesIO(cover_bytes)) as remote,Image.open(self.cover) as original:
            delta=sum(ImageStat.Stat(ImageChops.difference(original.convert('RGB').resize(remote.size,Image.Resampling.LANCZOS),remote.convert('RGB'))).mean)/3
            checks['cover']=delta<18 and abs(remote.width/remote.height-16/9)<.02
        result={'bvid':bvid,'aid':archive.get('aid'),'title':archive['title'],'state':archive.get('state'),
                'state_desc':archive.get('state_desc'),'submitted':True,'public':archive.get('state')==0,
                'video_sha256':sha(self.video),'cover_sha256':sha(self.cover),'platform_cover':url,
                'cover_mean_pixel_difference':round(delta,4),'metadata_checks':checks,
                'season_id':self.args.season,'section_id':self.args.section,'collection_added':False,
                'checked_at':datetime.now(UTC).isoformat()}
        common.save_json(self.result,result)
        if not all(checks.values()):
            print(json.dumps(result,ensure_ascii=False),flush=True)
            raise RuntimeError('Submitted, but metadata read-back needs correction; video must not be uploaded again')
        # Check before add; a retry after an uncertain response must not create a second entry.
        def members():
            parsed=json.loads(self.cli(['season','sections',str(self.args.season),'--json']))
            common.save_json(self.out/'collection-readback.json',parsed)
            def walk(value):
                if isinstance(value,dict):
                    if value.get('bvid')==bvid:
                        yield value
                    for item in value.values():
                        yield from walk(item)
                elif isinstance(value,list):
                    for item in value:
                        yield from walk(item)
            return list(walk(parsed))
        membership=members()
        # The collection add command can only resolve publicly available archives.
        if not membership and result['public']:
            self.cli(['season','add',str(self.args.section),'--vid',bvid])
            membership=members()
        result['collection_added']=any(int(v.get('sectionId',v.get('section_id',0)))==self.args.section for v in membership)
        result['collection_pending']=not result['collection_added']
        result['collection_entries']=membership
        common.save_json(self.result,result)
        print(json.dumps({k:v for k,v in result.items() if k!='collection_entries'},ensure_ascii=False),flush=True)
        return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package',type=Path,required=True)
    parser.add_argument('--cookie',type=Path,required=True)
    parser.add_argument('--biliup',type=Path,required=True)
    parser.add_argument('--mid',type=int,required=True)
    parser.add_argument('--season',type=int,required=True)
    parser.add_argument('--section',type=int,required=True)
    parser.add_argument('--tid',type=int,default=201)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--submit',action='store_true')
    mode.add_argument('--verify',action='store_true')
    mode.add_argument('--preflight',action='store_true',help='Check the account, category and collection without submitting')
    args=parser.parse_args()
    publisher=Publisher(args)
    try:
        if args.preflight:
            print(json.dumps(publisher.preflight(), ensure_ascii=False), flush=True)
        elif args.submit:
            publisher.submit()
        else:
            publisher.verify()
    except Exception as exc:
        print(console_safe(redact(str(exc),publisher.secrets)),flush=True)
        raise SystemExit(1) from None


if __name__=='__main__':
    main()
