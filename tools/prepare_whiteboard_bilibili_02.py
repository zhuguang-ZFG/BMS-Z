"""Package only the hash-verified polished cut for Bilibili; never submit it."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT/'assets/whiteboard/reference-labs-02/review/polish'
OUT = REVIEW.parent/'publication/bilibili'
STEM = 'reference-labs-02-polished'
PAPER = (245,235,215)
INK = (47,58,61)
BLUE = (67,115,137)
ORANGE = (184,120,48)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_review():
    receipt = json.loads((REVIEW/'workflow-validation.json').read_text(encoding='utf-8'))
    if receipt['status'] != 'passed':
        raise ValueError('Review workflow has not passed')
    for name, expected in receipt['artifacts'].items():
        if digest(REVIEW/name) != expected:
            raise ValueError(f'Review artifact changed: {name}')
    for name, expected in receipt['scripts'].items():
        if digest(ROOT/'tools'/name) != expected:
            raise ValueError(f'Review script changed: {name}')
    return receipt


def cover():
    """Use approved art crops; text is rendered deterministically, never generated."""
    im = Image.new('RGB',(1920,1080),PAPER)
    d = ImageDraw.Draw(im)
    zones=[]
    def text(s,xy,size,color=INK):
        f=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',size)
        box=d.textbbox(xy,s,font=f,anchor='lt')
        if not (65<=box[0]<box[2]<=1855 and 50<=box[1]<box[3]<=1030):
            raise ValueError(f'Cover text outside safe area: {s}')
        d.text(xy,s,font=f,fill=color,anchor='lt')
        zones.append(dict(text=s,box=box))
    text('小电讲电路',(95,72),48,BLUE)
    text('60 秒 · 电路实验',(1390,76),40,BLUE)
    d.line((95,150,1825,150),fill=(216,205,181),width=3)
    source=REVIEW.parent.parent
    for x,color,scene,crop in (
        (95,BLUE,'scene-01-identifiability',(115,255,610,550)),
        (1010,ORANGE,'scene-02-opamp-limits',(765,180,1225,505))):
        d.rounded_rectangle((x,200,x+815,960),radius=30,outline=color,width=5)
        if x==95:
            text('曲线重合',(x+45,248),96)
            text('参数就准？',(x+45,370),100,color)
            footer='参数辨识 · 独立验证'
        else:
            text('波形走样',(x+45,248),96)
            text('先查哪里？',(x+45,370),100,color)
            footer='运放 · 扫频与改幅度'
        art=Image.open(source/f'{scene}.png').convert('RGB').crop(crop)
        art.thumbnail((610,330),Image.Resampling.LANCZOS)
        im.paste(art,(x+(815-art.width)//2,520+(330-art.height)//2))
        text(footer,(x+45,887),44,color)
    im.save(OUT/'cover-1920x1080.png',optimize=True)
    im.resize((480,270),Image.Resampling.LANCZOS).save(OUT/'cover-mobile.png')
    return zones


def main():
    verify_review()
    OUT.mkdir(parents=True,exist_ok=True)
    for filename in (f'{STEM}-captioned.mp4',f'{STEM}.srt',f'{STEM}.vtt'):
        shutil.copyfile(REVIEW/filename,OUT/filename)
    zones=cover()
    video=OUT/f'{STEM}-captioned.mp4'
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
        'format=duration,size:stream=codec_name,codec_type,width,height,r_frame_rate,pix_fmt',
        '-of','json',str(video)]))
    v=next(s for s in probe['streams'] if s['codec_type']=='video')
    a=next(s for s in probe['streams'] if s['codec_type']=='audio')
    assert (v['codec_name'],v['width'],v['height'],v['r_frame_rate'],v['pix_fmt']) == ('h264',1920,1080,'60/1','yuv420p')
    assert a['codec_name']=='aac' and abs(float(probe['format']['duration'])-60)<.001
    title='曲线重合，参数就准了吗？再聊聊运放失真｜小电讲电路'
    description='''你看，短脉冲里两条曲线几乎重合，参数就找准了吗？咱们先把候选参数锁定，再拿独立数据对照。后半段看运放：先扫频，再改变输入幅度，一步步找波形走样的线索。

00:00 短脉冲里，曲线为何难分
00:06 电容相同，电阻翻倍
00:12 先锁定参数，再预测长脉冲
00:17 拿独立数据对照
00:24 又调了参数，记得另留验证数据
00:30 小信号扫频
00:36 频率不变，把输入调大
00:41 输入调小，再看波形
00:47 顶部变平，查输入范围和输出摆幅
00:53 结合器件条件与实测确认

读图说明：A/B 是一阶 RC 合成教学例中的两组候选模型，R1 分别为 16/32 mΩ，C1 均为 2200 F；短窗与长窗的坐标尺度不同。
运放部分使用简化放大通道模型，中、右面板均为 10 kHz，输入峰值分别为 2 V 和 50 mV，幅度各自归一化。SR = 0.05 V/μs 是模型值。削顶图是独立排查示意，不是该模型的输出；波形线索需要结合器件条件和实测核对。

配音：普通话女声 AI 合成。视频含固定中文字幕。
白板绘制流程参考 srt-whiteboard-animation（MIT）：https://github.com/geeklee/srt-whiteboard-animation'''
    metadata=dict(title=title,description=description,
        tags=['电池管理系统','BMS','参数辨识','电池建模','运算放大器','模拟电路','压摆率','电路仿真','科普','白板动画'],
        category='科技',duration_seconds=60,cover='cover-1920x1080.png',
        video_file=video.name,subtitle_file=f'{STEM}.srt',
        video_sha256=digest(video),cover_sha256=digest(OUT/'cover-1920x1080.png'),
        subtitle_sha256=digest(OUT/f'{STEM}.srt'),
        review_receipt_sha256=digest(REVIEW/'workflow-validation.json'),
        verified_media=dict(video_codec=v['codec_name'],audio_codec=a['codec_name'],width=v['width'],
            height=v['height'],fps=v['r_frame_rate'],pixel_format=v['pix_fmt'],bytes=int(probe['format']['size'])),
        proposed_collection_title='电池与模拟电路：60 秒白板科普',
        submission_note='视频已有固定字幕；外挂 SRT 作为附件保留，上传脚本不自动提交独立字幕。')
    (OUT/'submission.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (OUT/'submission.md').write_text(f'''# 小电讲电路 · B 站投稿包

- 标题：{title}
- 视频：`{video.name}`，60 秒、1080p60、固定中文字幕。
- 封面：`cover-1920x1080.png`；小图检查：`cover-mobile.png`。
- 字幕：`{STEM}.srt` / `{STEM}.vtt`。
- 建议合集：{metadata['proposed_collection_title']}。

## 简介

{description}

## 自动投稿

在本目录运行 `powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./upload-to-bilibili.ps1 -Action Validate` 可离线核对投稿文件与最新验收回执。

`-Action Login` 扫码登录，`-Action ListSeasons` 查看账号的合集小节；`-Action Publish -SectionId <小节ID>` 投稿并加入小节。若稿件已上传，使用 `-Action Publish -SectionId <小节ID> -Bvid <BV号>` 只执行加入合集，避免再次上传。

默认凭据路径为 `%LOCALAPPDATA%/biliup/cookies.json`，也可通过 `-CookieFile` 指定本地路径。未记录成功的 BV 号前，不视为已经投稿。旧版文件保留作历史资料，脚本只使用 submission.json 指定的精修版。

全片已通过自动画面、字幕和音轨同步检查；本次未新增完整人工听审。分区在发布前依据账号可用分类确认。
''',encoding='utf-8')
    artifacts=[video,OUT/f'{STEM}.srt',OUT/f'{STEM}.vtt',OUT/'submission.json',OUT/'cover-1920x1080.png',OUT/'cover-mobile.png']
    receipt=dict(status='ready_locally',published=False,review_receipt_sha256=metadata['review_receipt_sha256'],
        artifacts={p.name:digest(p) for p in artifacts},cover_text_zones=zones,
        limitations=['No complete human listening review','Login and collection selection required'])
    (OUT/'package-validation.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('PASS: packaged current verified cut, synchronized subtitles, and cover; no submission made.')


if __name__=='__main__':
    main()
