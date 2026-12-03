"""Rasterize the approved circuit states once for both aspect ratios."""
from __future__ import annotations

import hashlib
from pathlib import Path

from playwright.sync_api import sync_playwright

import capture
import common
import current_loop_model
import open_divider_motion as motion
import open_divider_review as art
import spec


def plates_for(slug):
    if slug == art.SLUG:
        renderer = motion
    else:
        import loaded_divider_motion as renderer
        if slug != renderer.art.SLUG:
            raise ValueError('Unknown divider lesson')
    source = spec.load_spec(slug)
    states = {state for segment in source['segments'] for beat in segment['beats']
              for _, state in renderer.states(beat)}
    if slug != art.SLUG:
        states.update((case,'compare-tall',reading) for case,view,reading in list(states) if view=='compare')
    return renderer, states


def build(slug=art.SLUG):
    renderer, states = plates_for(slug)
    opened = slug == art.SLUG
    cases = current_loop_model.open_divider_evidence() if opened else current_loop_model.loaded_divider_evidence()
    folder = renderer.PLATES
    folder.mkdir(parents=True, exist_ok=True)
    saved = common.load_json(folder/'plates.json', {}) or {}
    hashes = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=str(capture.chromium_exe()), headless=True)
        try:
            page = browser.new_page(viewport={'width':1200, 'height':672}, device_scale_factor=1)
            for state in sorted(states):
                case, view, reading, *nodes = state
                if opened:
                    svg = art.circuit(cases[case], view, reading, node_voltages=nodes[0])
                    width,height = 1200,672
                else:
                    tall = view=='compare-tall'
                    svg = renderer.art.circuit(cases[case], 'compare' if tall else view, reading, tall=tall)
                    width,height = (720,1349) if tall else (1220,564 if view=='compare' else 652)
                html = ('<meta charset="utf-8"><style>*{margin:0}body{font-family:"Microsoft YaHei",sans-serif;'
                        'background:#fffdf5}svg{display:block;'+f'width:{width}px;height:{height}px'+'}</style>'+svg)
                name = renderer.plate_name(state)
                hashes[name] = hashlib.sha256(html.encode()).hexdigest()
                if saved.get(name) == hashes[name] and (folder/name).is_file():
                    continue
                page.set_viewport_size({'width':width,'height':height})
                page.set_content(html)
                page.evaluate('document.fonts.ready')
                scratch = (folder/name).with_suffix('.part.png')
                page.screenshot(path=str(scratch))
                scratch.replace(folder/name)
        finally:
            browser.close()
    common.save_json(folder/'plates.json', hashes)
    print(f'{len(hashes)} states: {folder}')


if __name__ == '__main__':
    build()
