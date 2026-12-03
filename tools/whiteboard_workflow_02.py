"""Rebuild narration, reuse verified camera renders, and validate the review video."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys

from polish_whiteboard_labs_02 import DRAW_TIMING, NARRATION_SCRIPT, REVIEW, ROOT, SCENES, STEM
from voice_whiteboard_labs import digest
from motion_whiteboard_labs_02 import composition_dependencies


def run(script, *args):
    subprocess.run([sys.executable,'-X','utf8',str(ROOT/'tools'/script),*args],cwd=ROOT,check=True)


def motion_current(scene):
    receipt = REVIEW/f'{scene}-motion.json'
    output = REVIEW/f'{scene}-motion.mp4'
    if not receipt.exists() or not output.exists():
        return False
    meta = json.loads(receipt.read_text(encoding='utf-8'))
    return meta.get('composition_dependencies')==composition_dependencies() and all(meta.get(key)==digest(path) for key,path in (
        ('source_sha256',REVIEW/f'{scene}-whiteboard.mp4'),
        ('output_sha256',output),('timing_sha256',DRAW_TIMING),
        ('pen_trace_sha256',REVIEW/f'{scene}-pen-trace.json'),
        ('script_sha256',ROOT/'tools/motion_whiteboard_labs_02.py')))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-only',action='store_true',help='Validate without regenerating speech or frames')
    args = parser.parse_args()
    status = REVIEW/'workflow-validation.json'
    status.write_text(json.dumps({'status':'running','published':False})+'\n',encoding='utf-8')
    try:
        run('tests/test_whiteboard_experiment_overlay.py')
        if not args.check_only:
            run('polish_whiteboard_labs_02.py','prepare')
            for index,scene in enumerate(SCENES,1):
                if motion_current(scene):
                    print(f'CACHE: verified camera render {scene}',flush=True)
                else:
                    run('motion_whiteboard_labs_02.py',str(index))
            run('polish_whiteboard_labs_02.py','finish')
        run('check_whiteboard_polish_02.py')
        artifacts = [NARRATION_SCRIPT,DRAW_TIMING,REVIEW/'timing.json',
            REVIEW/f'{STEM}.mp4',REVIEW/f'{STEM}-captioned.mp4',
            REVIEW/'validation.json',REVIEW/'narration-validation.json',
            REVIEW/'visual-validation.json',REVIEW/'browser-validation.json',REVIEW/'index.html']
        result = dict(status='passed',published=False,
            artifacts={p.name:digest(p) for p in artifacts},
            scripts={p:digest(ROOT/'tools'/p) for p in (
                'whiteboard_workflow_02.py','polish_whiteboard_labs_02.py',
                'motion_whiteboard_labs_02.py','whiteboard_experiment_overlay.py','check_whiteboard_polish_02.py',
                'tests/test_whiteboard_experiment_overlay.py')},
            limitations=['No complete human listening review','Browser emulation, not physical phone testing'])
    except Exception as exc:
        status.write_text(json.dumps(dict(status='failed',published=False,error=str(exc)),
                                    ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        raise
    status.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'PASS: local review ready at {REVIEW / "index.html"}',flush=True)


if __name__=='__main__':
    main()
