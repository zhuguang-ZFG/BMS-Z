"""Make content stills, or --finished review of verified final videos.

No narration, invented episode timeline, captured clips, MP4 or publishing.
The page derives all twelve beats and the facts directly from the source JSON.
"""
from __future__ import annotations

import io
import argparse
import hashlib
import json
import os
import shutil
from html import escape
from pathlib import Path

from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright

import capture
import common
import compose
import precharge_visuals as visuals
import spec
import publish
import cover_art

SLUG='m04-precharge-gate'
OUT=common.MEDIA/'review'/f'{SLUG}-20261201'


def href(path: Path) -> str:
    return os.path.relpath(path,OUT).replace('\\','/')


def load_svg(page, name, *, second=9.9, width=1000, height=690):
    src=common.svg_source(name).read_text(encoding='utf-8')
    page.set_viewport_size({'width':width,'height':height})
    page.set_content('<body style="margin:0;background:#fffdf5">'+src+'</body>')
    page.evaluate('''([w,h,t])=>{const s=document.querySelector('svg');
      s.setAttribute('width',w);s.setAttribute('height',h);
      s.pauseAnimations();s.setCurrentTime(t)}''',[width,height,second])
    page.evaluate('document.fonts.ready')


def visible_text_boxes(page):
    return page.evaluate('''()=>[...document.querySelectorAll('svg text')].filter(el=>{
      for(let p=el;p&&p.tagName!=='BODY';p=p.parentElement){
        const s=getComputedStyle(p);if(s.display==='none'||s.visibility==='hidden'||+s.opacity<.01)return false;
      }return true;
    }).map(el=>{const r=el.getBoundingClientRect();return {text:el.textContent,x:r.x,y:r.y,w:r.width,h:r.height}})''')


def validate_handoff(page):
    load_svg(page,'m04-precharge-permit.svg')
    checks=[]
    # Probe both sides of each event; SMIL stores exact boundaries as float32.
    checkpoints=[0,.01,1,2.99,3.01,3.5,4.59,4.61,5,6.39,6.41,7,8.19,8.21,9,10,12]
    for t in checkpoints:
        phase=max(i for i,s in enumerate(visuals.PERMIT_STATES) if t>=s[0]*visuals.DURATION-1e-8)
        _,_,_,closed,k2=visuals.PERMIT_STATES[phase]
        page.evaluate('t=>document.querySelector("svg").setCurrentTime(t)',t)
        state=page.evaluate('''()=>{
          const list=document.getElementById('k1-contact').transform.animVal;
          const k=list.numberOfItems?list.getItem(0):null;
          return {angle:k?k.angle:0,k2:+getComputedStyle(document.getElementById('k2-closed').parentElement).opacity,
            active:[0,1,2,3,4].filter(n=>+getComputedStyle(document.getElementById('phase-'+n)).opacity>.99)}
        }''')
        assert state['active']==[phase],(t,state)
        assert (abs(state['angle'])<.01)==closed,(t,state)
        assert (state['k2']>.99)==k2,(t,state)
        checks.append({'presentation_second':t,**state})
        if t in (1,3.5,5,7,9):
            page.screenshot(path=str(OUT/f'handoff-{phase+1:02d}.png'))
    return checks


def contact_sheet(frames,aspect):
    tw,th,cols=(480,270,3) if aspect=='16x9' else (270,480,4)
    sheet=Image.new('RGB',(cols*tw,((len(frames)+cols-1)//cols)*(th+36)), '#fffdf5')
    d=ImageDraw.Draw(sheet)
    for i,p in enumerate(frames):
        thumb=Image.open(p).convert('RGB').resize((tw,th),Image.Resampling.LANCZOS)
        x,y=(i%cols)*tw,(i//cols)*(th+36)
        sheet.paste(thumb,(x,y))
        d.text((x+10,y+th+5),f'{i+1:02d} / 内容审阅 · 未配音',font=common.font('text',20),fill='#293b3a')
    sheet.save(OUT/f'contact-{aspect}.jpg',quality=93)


def review_html(source,frames):
    cards=[]
    for i,(seg,beat,index) in enumerate(spec.beats(source)):
        bid=spec.beat_id(seg,beat,index)
        svg=beat.get('svg')
        asset=f'<details><summary>播放这张源动画（展示时间，非产品时限）</summary><object data="{href(common.svg_source(svg))}" type="image/svg+xml"></object></details>' if svg else ''
        captions=' / '.join(row['t'] for row in beat['on_screen'])
        cards.append(f'''<article id="{bid}"><h2>{i+1:02d} · {escape(seg['title'])}</h2>
          <div class="frames"><a href="{frames['16x9'][i].name}"><img src="{frames['16x9'][i].name}" alt="横版分镜 {i+1}"></a>
          <a class="portrait" href="{frames['9x16'][i].name}"><img src="{frames['9x16'][i].name}" alt="竖版分镜 {i+1}"></a></div>
          <p class="screen">屏幕：{escape(captions)}</p><p><strong>旁白：</strong>{escape(beat['vo'])}</p>
          <p class="facts">事实：{' / '.join(beat['facts'])}</p>{asset}</article>''')
    facts=json.loads((common.ROOT/source['facts_file']).read_text(encoding='utf-8'))['facts']
    fact_rows=''
    for fact in facts:
        refs=[]
        for source in fact['sources']:
            label=escape(source.get('path',source.get('url',''))+' · '+source['locator'])
            target=href(common.ROOT/source['path']) if 'path' in source else source['url']
            refs.append(f'<a href="{escape(target,quote=True)}">{label}</a>')
        fact_rows+=f'<tr><td>{fact["id"]}</td><td>{escape(fact["claim"])}</td><td>{"<br>".join(refs)}</td></tr>'
    html='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
      <title>m04 预充超时 · 内容审阅</title><style>
      *{box-sizing:border-box}body{max-width:1280px;margin:auto;padding:32px 24px;background:#eee9dd;color:#293b3a;font:18px/1.8 "Microsoft YaHei",sans-serif}
      h1{font-size:32px}h2{font-size:24px}a{color:#176b73}article{background:#fffdf5;margin:32px 0;padding:24px;border-radius:12px}
      .frames{display:grid;grid-template-columns:minmax(0,1fr) 21%;align-items:start;gap:18px}.frames img{width:100%;display:block}
      .screen{color:#176b73}.facts,summary{color:#626d65}object{width:100%;aspect-ratio:1000/690}
      table{border-collapse:collapse;background:#fffdf5}td{border:1px solid #ccc4b4;padding:14px}header{border-bottom:2px solid #176b73}
      @media(max-width:700px){body{padding:16px}.frames{grid-template-columns:1fr}.portrait{display:none}}
      </style><header><p>小电讲电路 / 微课 04 / 2026-12-01 内容审阅</p>
      <h1>预充超时，能多等几秒再合闸吗？</h1>
      <p>本页是新分镜的静态构图与源动画，画面截取最终状态；示例字幕仅供检查排版，不表示配音同步。旁白和字幕尚未重录、定时；不代表成片或发布包。点击画面可查看原尺寸。</p>
      <p>贯穿算例：400 V / 1 mF / 170 Ω。95% 不触发主闸；许可、命令、动作确认分开。异常 40 V 只作教学示意。</p>
      <p><a href="contact-16x9.jpg">横版总览</a> · <a href="contact-9x16.jpg">竖版总览</a> · <a href="#facts">事实台账</a></p></header>'''
    html+=''.join(cards)+f'<h2 id="facts">事实台账</h2><table>{fact_rows}</table></html>'
    voice_meta=OUT/'opening-huihui.json'
    if voice_meta.exists():
        m=json.loads(voice_meta.read_text(encoding='utf-8'))
        player=f'''<article><h2>普通话女声开场试听 · {m['seconds']:.1f} 秒</h2>
          <audio controls preload="metadata" src="opening-huihui.mp3">请打开下面的 MP3 链接试听。</audio>
          <p><a href="opening-huihui.mp3">打开 MP3</a> · <a href="opening-huihui.wav">无损 WAV</a> · <a href="opening-huihui.srt">试听字幕 SRT</a></p>
          <p>{escape(m['text'])}</p><p>本机离线女声 Huihui，语速档位 1；不含背景音乐。内容已确认，音色与语速待试听。字幕依据实测总时长按字数分配，尚非逐字对齐。</p></article>'''
        html=html.replace('</header>','</header>'+player)
        html=html.replace('旁白和字幕尚未重录、定时；不代表成片或发布包。','开场试听已单独生成，整集尚未重录、定时；不代表成片或发布包。')
    (OUT/'index.html').write_text(html,encoding='utf-8')


def finished_review():
    """Keep final review separate from publishing; require audit of these exact files."""
    OUT.mkdir(parents=True,exist_ok=True)
    source=spec.load_spec(SLUG)
    tl=spec.timeline(SLUG)
    work=common.EPISODES/SLUG
    reports={}
    for aspect in common.ASPECTS:
        video=common.OUT/f'{SLUG}-{aspect}.mp4'
        report=common.load_json(work/f'{SLUG}-{aspect}-audit.json')
        if not report or report['failures']:
            raise RuntimeError(f'{aspect}: final audit missing or failed')
        if report['video_sha256']!=hashlib.sha256(video.read_bytes()).hexdigest():
            raise RuntimeError(f'{aspect}: audit is stale; audit this final file again')
        reports[aspect]=report
        shutil.copy2(common.ROOT/'.local'/f'contact-{SLUG}-{aspect}-p1.png',OUT/f'final-contact-{aspect}.png')
    covers={}
    for key in ('16x9','3x4'):
        img,meta=publish.cover_image(SLUG,key)
        failures=cover_art.selftest_zone_hits(meta)
        for line in meta['title_lines']+meta['chip_lines']+[meta['q_line']]:
            if line['width']>line['max_w']+.5:
                failures.append(f'Cover text exceeds width: {line["text"]}')
        if failures:
            raise RuntimeError(f'{key} cover: {failures}')
        img.convert('RGB').save(OUT/f'cover-{key}.jpg',quality=94)
        covers[key]=meta
    srt=spec.srt(tl)
    (OUT/'episode.srt').write_text(srt,encoding='utf-8')
    (OUT/'episode.vtt').write_text('WEBVTT\n\n'+srt.replace(',', '.'),encoding='utf-8')
    # Extract the delivered AAC track for a convenient full-episode listening copy.
    common.ff('-loglevel','error','-i',str(common.OUT/f'{SLUG}-16x9.mp4'),
              '-vn','-c:a','libmp3lame','-b:a','192k',str(OUT/'episode-huihui.mp3'))
    # Actual rendered contactor sequence, not a stand-in SVG screenshot.
    beat=next(e for e in tl['beats'] if e['id']=='s01-003')
    labels=['许可待核对','全部许可成立','命令已发，动作未确认','主路径动作已确认','断开预充K2']
    times=[5,12.65,13.8,15.2,16.2]
    frames=[]
    for i,(label,second) in enumerate(zip(labels,times,strict=True),1):
        for aspect in common.ASPECTS:
            name=f'final-handoff-{i:02d}-{aspect}.jpg'
            common.ff('-loglevel','error','-ss',str(beat['start']+second),
                      '-i',str(common.OUT/f'{SLUG}-{aspect}.mp4'),'-frames:v','1','-q:v','2',str(OUT/name))
            frames.append({'label':label,'second':beat['start']+second,'aspect':aspect,'file':name})
    def link(path,label):
        return f'<a href="{escape(href(path),quote=True)}">{escape(label)}</a>'
    players=[]
    for aspect,label in [('16x9','横版 · 1920×1080'),('9x16','竖版 · 1080×1920')]:
        url=escape(href(common.OUT/f'{SLUG}-{aspect}.mp4'),quote=True)
        poster=f'final-handoff-04-{aspect}.jpg'
        players.append(f'<article><h2>{label}</h2><video class="v{aspect}" controls preload="metadata" poster="{poster}" src="{url}"></video><p><a href="{url}">打开 / 保存 MP4</a> · <a href="final-contact-{aspect}.png">真实成片抽帧总览</a></p><a href="final-contact-{aspect}.png"><img src="final-contact-{aspect}.png" alt="{label}逐拍总览"></a></article>')
    chapters=[]
    for second,title in publish.chapters(tl):
        chapters.append(f'<li><button data-time="{second:.3f}">{publish.ts(second)} · {escape(title)}</button></li>')
    table=[]
    for aspect,report in reports.items():
        v,a,loudness=report['video_stats'],report['audio_stats'],report['output_loudness']
        table.append(f'<tr><td>{aspect}</td><td>{int(v["frames"])}</td><td>{loudness["lufs"]:.2f} LUFS</td><td>{loudness["true_peak_dbtp"]:.2f} dBTP</td><td>{a["dc_offset"]:.6f}</td><td>{v["flash_ratio"]*100:.3f}%</td><td>0 项失败</td></tr>')
    sequence=''.join(f'<figure><a href="{f["file"]}"><img src="{f["file"]}" alt="{escape(f["label"])}"></a><figcaption>{escape(f["label"])} · {f["second"]:.2f}s</figcaption></figure>' for f in frames if f['aspect']=='16x9')
    text=''.join(f'<p><strong>{i:02d} · {escape(e["seg_title"])}</strong><br>{escape(e["vo"])}</p>' for i,e in enumerate(tl['beats'],1))
    html=f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>小电讲电路 · 预充专题成片审阅</title><style>
*{{box-sizing:border-box}}body{{max-width:1280px;margin:auto;padding:28px 22px;background:#eee9dd;color:#293b3a;font:18px/1.8 "Microsoft YaHei",sans-serif}}
h1{{font-size:32px}}h2{{font-size:24px}}a{{color:#176b73}}article{{background:#fffdf5;margin:24px 0;padding:24px;border-radius:12px}}
video,img{{max-width:100%;height:auto}}video{{display:block;width:100%;background:#101820}}video.v9x16{{width:360px;margin:auto}}audio{{width:100%}}
.gallery{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}}figure{{margin:0}}table{{border-collapse:collapse;width:100%}}td,th{{padding:9px;border:1px solid #ccc4b4;text-align:left}}
button{{font:inherit;color:#176b73;background:transparent;border:0;text-align:left;cursor:pointer}}.scroll{{overflow-x:auto}}.cover-tall{{max-width:360px}}@media(max-width:700px){{body{{padding:12px}}article{{padding:14px}}.gallery{{grid-template-columns:1fr}}}}
</style><header><p>小电讲电路 / 卷二 · 第32章 · 预充专题 / 2026-12-01</p>
<h1>{escape(source['title'])}</h1><p>横竖版均为 190.167 秒 / 5705 帧 / 30 fps。内容、Huihui 普通话女声及语速已确认，本页供最终画面与声音审阅。</p>
<p>本片属于32.4预充专题，兼顾32.7测量时序；先修RC、测量链与保护反馈。两卷51章、507个编号知识节已登记为制作覆盖课单，逐章精讲尚待制作。</p>
<p>{link(common.ROOT/'tools/video/COLLECTION.md','两卷逐章课单')} · {link(common.ROOT/'tools/video/TEACHING_STYLE.md','教学方法与参考来源')} · {link(common.ROOT/source['facts_file'],'事实台账')}</p></header>
<article><h2>本版可重点看这几处</h2><p>电压表与波形同步；许可、命令、动作确认、断K2分别出现；阻热与容储分账；横版侧栏和竖版上下栏分别排版；保留“小电讲电路”笔注。40 V为异常教学示意，95%不是单独合闸条件。</p><ol>{''.join(chapters)}</ol><p>点击章节可跳转横版播放器。视频已有中文字幕；<a href="episode.srt">下载SRT字幕</a>。</p></article>
{''.join(players)}<article><h2>完整女声与字幕</h2><audio controls preload="metadata" src="episode-huihui.mp3"></audio><p><a href="episode-huihui.mp3">整集音频MP3</a> · <a href="episode.srt">SRT</a> · <a href="episode.vtt">WebVTT</a></p><p>使用已确认的离线女声，实测词事件安排字幕；峰值轻压与20 Hz直流滤除用于混音。最终听感仍请以播放器试听为准。</p><details><summary>展开十二拍旁白</summary>{text}</details></article>
<article><h2>接触器交接 · 成片实际抽帧</h2><div class="gallery">{sequence}</div></article>
<article><h2>修订封面</h2><p>使用卷二 / 第32章定位，参数限定为400 V算例。</p><div class="gallery"><a href="cover-16x9.jpg"><img src="cover-16x9.jpg" alt="横版封面"></a><a href="cover-3x4.jpg"><img class="cover-tall" src="cover-3x4.jpg" alt="竖版封面"></a></div></article>
<article><h2>最终文件检查</h2><div class="scroll"><table><tr><th>画幅</th><th>帧数</th><th>响度</th><th>真峰值</th><th>直流偏置</th><th>亮度跳变比例</th><th>结果</th></tr>{''.join(table)}</table></div><p>两版均无黑白帧、削波或旁白起点迟到；成片画面与渲染底板一致，音轨与本次混音匹配。<a href="finished-review.json">检查数据与文件SHA-256</a>。</p><p>尚未生成本版发布包或投稿。用户确认成片后进入发布准备。</p></article>
<script>document.querySelectorAll('[data-time]').forEach(b=>b.addEventListener('click',()=>{{const v=document.querySelector('video');v.currentTime=+b.dataset.time;v.scrollIntoView({{behavior:'smooth',block:'center'}});v.focus()}}))</script></html>'''
    approval=common.load_json(OUT/'approval.json')
    approved=bool(approval and all(approval['video_sha256'].get(a)==r['video_sha256'] for a,r in reports.items())
        and all(approval['cover_sha256'].get(a)==hashlib.sha256((OUT/f'cover-{a}.jpg').read_bytes()).hexdigest() for a in covers))
    delivery=common.load_json(OUT/'delivery.json') if approved else None
    publication=None
    if approved:
        html=html.replace('内容、Huihui 普通话女声及语速已确认，本页供最终画面与声音审阅。',
                          '内容、Huihui普通话女声、语速、成片与封面均已确认，本页保留播放与检查记录。')
    if delivery:
        package=common.ROOT/delivery['package']
        receipt=package.with_name(package.name+'-submission')/'publication-result.json'
        publication=common.load_json(receipt)
        status='本版发布包已准备完成，尚未投稿。'
        if publication and publication.get('submitted'):
            if (publication.get('video_sha256')!=reports['16x9']['video_sha256'] or
                publication.get('cover_sha256')!=approval['cover_sha256']['16x9']):
                raise RuntimeError('Publication receipt belongs to different video or cover files')
            bvid=escape(publication['bvid'],quote=True)
            state=escape(publication.get('state_desc') or str(publication.get('state')))
            collection='已加入“小电讲电路”合集。' if publication.get('collection_added') else '合集挂接尚待完成。'
            status=(f'本版已投稿；平台状态：{state}。<a href="https://www.bilibili.com/video/{bvid}/">{bvid}</a>。'
                    f'{collection}最后核验：{escape(publication["checked_at"])}。'
                    +link(receipt,'投稿回执')+' · ')
        html=html.replace('尚未生成本版发布包或投稿。用户确认成片后进入发布准备。',
            status+link(common.ROOT/delivery['archive'],'下载完整发布包ZIP')+' · '+link(common.ROOT/delivery['package']/'README.md','发布包说明（投稿前快照）'))
    (OUT/'index.html').write_text(html,encoding='utf-8')
    common.save_json(OUT/'finished-review.json',{'kind':'finished-review','status':'approved' if approved else 'awaiting-user-review',
        'audits':reports,'cover_checks':covers,'handoff_frames':frames,'publish_package_generated':bool(delivery),
        'publication':publication})
    print(OUT/'index.html')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--finished',action='store_true')
    args=parser.parse_args()
    if args.finished:
        return finished_review()
    if (OUT/'finished-review.json').exists():
        raise RuntimeError('This episode already has a finished review; use --finished to refresh it.')
    OUT.mkdir(parents=True,exist_ok=True)
    source=spec.load_spec(SLUG)
    assert not spec.check(SLUG)
    frame_meta={'series_line':spec.timeline_series_line(source),'checklist':source['checklist'],'visual_system':source['visual_system']}
    frames={a:[] for a in common.ASPECTS}
    report={'kind':'content-review-stills','narration_recorded':False,'video_rendered':False,'text_overflow':[], 'reduced_motion':{}}
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=str(capture.chromium_exe()),headless=True)
        page=browser.new_page(color_scheme='light',device_scale_factor=1)
        report['handoff']=validate_handoff(page)
        for name in visuals.sources():
            load_svg(page,name)
            for box in visible_text_boxes(page):
                if box['x']<0 or box['y']<0 or box['x']+box['w']>1000.5 or box['y']+box['h']>690.5:
                    report['text_overflow'].append({'svg':name,**box})
            page.screenshot(path=str(OUT/name.replace('.svg','.png')))
            page.emulate_media(reduced_motion='reduce')
            page.evaluate('document.querySelector("svg").setCurrentTime(.1)')
            first=page.screenshot(path=str(OUT/name.replace('.svg','-still.png')))
            page.evaluate('document.querySelector("svg").setCurrentTime(9.9)')
            final=page.screenshot()
            report['reduced_motion'][name]=hashlib.sha256(first).digest()==hashlib.sha256(final).digest()
            page.emulate_media(reduced_motion='no-preference')
        for aspect,geo in common.ASPECTS.items():
            page.emulate_media(color_scheme=common.VIDEO_THEME)
            lay=compose.Layout(geo)
            for i,(seg,beat,_index) in enumerate(spec.beats(source)):
                e={**beat,'svg':beat.get('svg'),'seg_title':seg['title']}
                caption=spec.split_captions(beat['vo'])[0]
                img=compose.beat_base(geo,lay,frame_meta,e,caption,progress=i/12)
                if e['svg']:
                    x,y,w,h=map(int,geo.figure_rect(e['layout'],common.svg_ratio(common.svg_source(e['svg']))))
                    load_svg(page,e['svg'],width=w,height=h)
                    frame=Image.open(io.BytesIO(page.screenshot())).convert('RGB')
                    img.paste(frame,(x,y))
                path=OUT/f'beat-{i+1:02d}-{aspect}.jpg'
                img.save(path,quality=94)
                frames[aspect].append(path)
            contact_sheet(frames[aspect],aspect)
        browser.close()
    review_html(source,frames)
    (OUT/'review-checks.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print(OUT/'index.html')
    assert not report['text_overflow'],'SVG text extends outside the frame'
    assert all(report['reduced_motion'].values()),'Reduced-motion output must be stable'


if __name__=='__main__':
    main()
