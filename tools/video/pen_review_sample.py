"""Render a focused, narrated circuit-drawing sample through the production layout."""
from __future__ import annotations

import subprocess

from PIL import Image, ImageDraw

import common
import compose
import precharge_director as director
import spec

SLUG='m04-precharge-gate-enhanced-pen'


def frame(timeline,beat,aspect,second):
    geo=common.ASPECTS[aspect]
    caption=next((txt for a,b,txt in spec.beat_captions(beat) if a<=second<b),'')
    img=compose.beat_base(geo,compose.Layout(geo),timeline,beat,caption)
    source_t=compose.clip_frame_index(beat,round(second*common.FPS))/common.FPS
    director.draw(img,geo,beat,second,source_t)
    return img


def build():
    timeline=spec.timeline(SLUG)
    beat=timeline['beats'][2]
    out=common.MEDIA/'review'/f'{SLUG}-20261201'
    out.mkdir(parents=True,exist_ok=True)
    times=[.2,1.2,2.8,4.5,6.2,8.,9.8,11.5]
    for aspect in common.ASPECTS:
        thumb=(576,324) if aspect=='16x9' else (270,480)
        sheet=Image.new('RGB',(thumb[0]*4,(thumb[1]+36)*2),director.PAPER)
        for i,t in enumerate(times):
            img=frame(timeline,beat,aspect,t)
            img.save(out/f'pen-{aspect}-{i}.png')
            x,y=(i%4)*thumb[0],(i//4)*(thumb[1]+36)
            sheet.paste(img.resize(thumb,Image.Resampling.LANCZOS),(x,y+36))
            ImageDraw.Draw(sheet).text((x+12,y+5),f'{beat["start"]+t:.2f} s',font=common.font('text',20),fill=director.INK)
        sheet.save(out/f'pen-contact-{aspect}.png')
    aspect='16x9'
    geo=common.ASPECTS[aspect]
    silent=out/'pen-sample-silent.mp4'
    with (out/'pen-sample-encoder.log').open('wb') as log:
        process=subprocess.Popen([common.ffmpeg_exe(),'-y','-v','error','-f','rawvideo','-pix_fmt','rgb24',
            '-s',f'{geo.w}x{geo.h}','-r',str(common.FPS),'-i','-','-c:v','libx264','-preset','fast',
            '-crf','20','-pix_fmt','yuv420p','-an',str(silent)],stdin=subprocess.PIPE,stderr=log)
        try:
            for i in range(round(beat['dur']*common.FPS)):
                process.stdin.write(frame(timeline,beat,aspect,i/common.FPS).tobytes())
            process.stdin.close()
            if process.wait()!=0:
                raise RuntimeError('Sample encoder failed; see pen-sample-encoder.log')
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
    common.ff('-v','error','-i',str(silent),'-ss',str(beat['start']),'-i',
        str(common.OUT/'m04-precharge-gate-enhanced-16x9.mp4'),'-map','0:v:0','-map','1:a:0',
        '-t',str(round(beat['dur']*common.FPS)/common.FPS),'-c:v','copy','-c:a','aac','-b:a','192k',
        '-movflags','+faststart',str(out/'pen-sample.mp4'))
    print(out/'pen-sample.mp4')


if __name__=='__main__':
    build()
