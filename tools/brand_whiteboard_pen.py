"""Create the approved channel-branded whiteboard pen from the pinned skill asset."""
from __future__ import annotations

from pathlib import Path
import hashlib
import json

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'tmp/srt-whiteboard-animation/assets/drawing-hand.png'
OUTPUT = ROOT/'assets/whiteboard/reference-labs-02/review/polish/branded-pen.png'
BRAND = '小电讲电路'


def main():
    original = cv2.imread(str(SOURCE), cv2.IMREAD_UNCHANGED)
    if original is None or original.shape != (1472, 1069, 4):
        raise ValueError('Unexpected pinned whiteboard hand image')

    source_pixels = original.copy()
    # Straighten the barrel to edit only the lettering, away from its outline/hand.
    h, w = original.shape[:2]
    angle = np.deg2rad(39)
    rw = int(np.ceil(w*np.cos(angle)+h*np.sin(angle)))
    rh = int(np.ceil(h*np.cos(angle)+w*np.sin(angle)))
    rotation = cv2.getRotationMatrix2D((w/2, h/2), 39, 1)
    rotation[:, 2] += (rw/2-w/2, rh/2-h/2)
    straight = cv2.warpAffine(original, rotation, (rw,rh))
    x0,y0,x1,y1 = 508,622,982,705
    patch = straight[y0:y1,x0:x1].copy()
    old_ink = (cv2.cvtColor(patch[:,:,:3], cv2.COLOR_BGR2GRAY)<210).astype(np.uint8)
    old_ink = cv2.dilate(old_ink, np.ones((5,5),np.uint8))*255
    patch[:,:,:3] = cv2.inpaint(patch[:,:,:3],old_ink,5,cv2.INPAINT_TELEA)
    patch[:,:,3] = old_ink
    label = Image.fromarray(cv2.cvtColor(patch,cv2.COLOR_BGRA2RGBA))
    draw = ImageDraw.Draw(label)
    font_path = Path('C:/Windows/Fonts/msyhbd.ttc')
    font = ImageFont.truetype(str(font_path), 78)
    box = draw.textbbox((0, 0), BRAND, font=font, stroke_width=0)
    x = (x1-x0-(box[2]-box[0]))//2-box[0]
    y = (y1-y0-(box[3]-box[1]))//2-box[1]
    draw.text((x, y), BRAND, font=font, fill=(22, 26, 31, 255))
    layer = np.zeros_like(straight)
    layer[y0:y1,x0:x1] = cv2.cvtColor(np.array(label),cv2.COLOR_RGBA2BGRA)
    warped = cv2.warpAffine(layer, cv2.invertAffineTransform(rotation),(w,h))
    alpha = warped[:, :, 3:4].astype(np.float32)/255
    base = original[:, :, :3].astype(np.float32)
    original[:, :, :3] = (warped[:, :, :3]*alpha+base*(1-alpha)).clip(0,255).astype(np.uint8)
    # Do not change the original silhouette when replacing text.
    outside_patch = warped[:,:,3] == 0
    assert np.array_equal(original[:,:,:3][outside_patch],source_pixels[:,:,:3][outside_patch])

    # Remove the upstream illustration's green chroma fringe without changing the hand.
    b,g,r,a = cv2.split(original)
    fringe = (g.astype(np.int16) > 100) & (g.astype(np.int16) > r.astype(np.int16)*1.12) & (g.astype(np.int16) > b.astype(np.int16)*1.18)
    a[fringe] = 0
    original[:, :, 3] = a
    # Retain the hand and a short wrist, then feather the cut instead of a hard edge.
    original = original[:980].copy()
    fade = np.clip((979-np.arange(980))/100,0,1)
    fade = fade*fade*(3-2*fade)
    original[:,:,3] = np.rint(original[:,:,3]*fade[:,None]).astype(np.uint8)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(OUTPUT), original):
        raise OSError(f'Could not write {OUTPUT}')
    ys,xs = np.where(original[:,:,3]>0)
    tip_x,tip_y = 108,66
    metadata = dict(brand=BRAND, source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                    output_sha256=hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
                    font_sha256=hashlib.sha256(font_path.read_bytes()).hexdigest(),
                    tip_anchor_x=float((tip_x-xs.min())/(xs.max()-xs.min())),
                    tip_anchor_y=float((tip_y-ys.min())/(ys.max()-ys.min())),
                    unchanged_rgb_outside_letter_patch=True, wrist_fade_rows=100)
    OUTPUT.with_suffix('.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'Wrote {OUTPUT}')


if __name__ == '__main__':
    main()
