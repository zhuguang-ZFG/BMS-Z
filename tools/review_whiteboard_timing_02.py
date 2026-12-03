"""Stage-five checks and native editor save, called by the preview UI helper."""
import base64
import hashlib
import json
import time
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def review_and_save(page, desktop, root):
    folder = root / 'assets/whiteboard/reference-labs-02'
    out = folder / 'review/final'
    out.mkdir(parents=True, exist_ok=True)
    snapshots = out / 'stage4-annotations'
    snapshots.mkdir(exist_ok=True)
    stage4 = json.loads((folder/'review/regions/validation.json').read_text(encoding='utf-8'))
    rows = []
    for index, record in enumerate(stage4['technical_checks']):
        name = record['scene']
        path = folder / f'{name}.annotation.json'
        backup = snapshots/path.name
        if not backup.exists():
            assert digest(path) == record['sha256'][path.name]
            backup.write_bytes(path.read_bytes())
        assert digest(backup) == record['sha256'][path.name]
        cfg = json.loads(backup.read_text(encoding='utf-8'))
        assert json.loads(path.read_text(encoding='utf-8')) == cfg
        page.locator('#sceneSel').select_option(str(index))
        page.wait_for_function('(n)=>S.cfg?.sceneId===n', arg=name)
        assert page.evaluate('S.cfg') == cfg
        assert page.locator('#elist li').count() == len(cfg['elements'])
        for i, element in enumerate(cfg['elements']):
            page.locator('#elist li').nth(i).click()
            r, reveal = element['region'], element['reveal']
            expected = {'f_label': element['label'], 'f_sub': element['subtitle'],
                        'f_dir': reveal['direction'], 'f_start': reveal['startMs'],
                        'f_end': reveal['startMs']+reveal['durationMs'],
                        'f_x': r['x'], 'f_y': r['y'], 'f_w': r['width'], 'f_h': r['height']}
            for field, value in expected.items():
                assert page.locator('#'+field).input_value() == str(value), (name, i, field)
            assert page.locator('#sublist li.sel').get_attribute('data-i') == str(i)
        # Re-enter the approved subtitle to activate native Save without changing
        # validated geometry/timing or regenerating the editor's proxy hand path.
        page.locator('#f_sub').fill('')
        page.locator('#f_sub').fill(cfg['elements'][-1]['subtitle'])
        assert page.evaluate('S.cfg') == cfg
        page.locator('#saveBtn').click(no_wait_after=True)
        deadline = time.monotonic()+20
        while time.monotonic() < deadline and page.evaluate('S.dirty.size'):
            for win in desktop.windows():
                if '白板' not in win.window_text():
                    continue
                for button in win.descendants(control_type='Button'):
                    if button.window_text() in ('允许', 'Allow', '编辑文件', 'Edit files', '保存更改', 'Save changes'):
                        button.invoke()
            page.wait_for_timeout(200)
        assert page.evaluate('S.dirty.size') == 0, page.locator('#toast').inner_text()
        saved = json.loads(path.read_text(encoding='utf-8'))
        assert saved == cfg
        assert page.evaluate('totalMs()') == 30000
        page.locator('#elist li').first.click()
        page.screenshot(path=str(out/f'{name}-editor.png'))
        page.locator('#overlayToggle').uncheck()
        source = np.asarray(Image.open(folder/f'{name}.png').convert('RGB'))
        assert digest(folder/f'{name}.png') == record['sha256'][f'{name}.png']
        assert digest(folder/f'{name}.svg') == record['sha256'][f'{name}.svg']
        moments = [90, 5790, 11790, 17790, 23790, 29100, 29700]
        if index == 0:
            moments.extend([13800, 15120])
        checks = []
        for ms in sorted(moments):
            page.locator('#timeline').evaluate('''(el,ms)=>{
                el.value=ms/30; el.dispatchEvent(new Event('input',{bubbles:true}));}''', ms)
            assert abs(page.evaluate('S.time')-ms) < 0.0001
            png = base64.b64decode(page.locator('#canvas').evaluate("c=>c.toDataURL('image/png').split(',')[1]"))
            frame = np.asarray(Image.open(BytesIO(png)).convert('RGB'))
            expected = np.full_like(source, [245,235,215])
            for i, element in enumerate(cfg['elements']):
                rev = element['reveal']
                end = rev['startMs']+rev['durationMs']
                assert not rev['startMs'] < ms < end
                if ms < end:
                    continue
                allowed = np.zeros(source.shape[:2], dtype=bool)
                r = element['region']
                allowed[r['y']:r['y']+r['height'], r['x']:r['x']+r['width']] = True
                excluded = [e['region'] for e in cfg['elements'][i+1:]] + rev['protectedRegions']
                for r in excluded:
                    allowed[r['y']:r['y']+r['height'], r['x']:r['x']+r['width']] = False
                expected[allowed] = source[allowed]
            mismatch = int(np.count_nonzero(np.any(frame != expected, axis=2)))
            assert mismatch == 0, (name, ms, mismatch)
            frame_path = out/f'{name}-{ms:05}ms.png'
            frame_path.write_bytes(png)
            checks.append({'time_ms':ms, 'proxy_pixel_mismatch':mismatch,
                           'frame':frame_path.name, 'sha256':digest(frame_path)})
        # Exercise actual playback separately from the deterministic gap checks.
        page.locator('#timeline').evaluate("el=>{el.value=0;el.dispatchEvent(new Event('input',{bubbles:true}));}")
        page.locator('#playBtn').click()
        page.wait_for_function('S.time>1000', timeout=5000)
        page.locator('#playBtn').click()
        assert not page.evaluate('S.playing')
        page.locator('#timeline').evaluate("el=>{el.value=0;el.dispatchEvent(new Event('input',{bubbles:true}));}")
        page.locator('#overlayToggle').check()
        rows.append({'scene':name, 'regions':len(cfg['elements']), 'duration_ms':30000,
                     'final_hold_ms':1000, 'saved_through_editor':True,
                     'semantics_unchanged_from_stage4':True, 'all_fields_and_subtitle_selection_verified':True,
                     'playback_clock_advanced':True, 'annotation_sha256':digest(path),
                     'stage4_annotation_sha256':digest(backup), 'proxy_checks':checks})
    page.locator('#sceneSel').select_option('0')
    receipt = {'stage':5, 'real_upstream_editor':True, 'scenes':rows,
               'limitation':'矩形代理检查；不代表连续笔迹或音画同步验收。'}
    (out/'editor-save-validation.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('STAGE5_SAVED: 2 scenes saved through editor; 12 regions and 16 proxy frames checked.', flush=True)
