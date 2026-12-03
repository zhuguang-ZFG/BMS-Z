"""Regression checks for readable, timed handwriting on the existing video."""
import json
import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import motion_whiteboard_labs_02 as motion


class ExperimentOverlayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contexts=[motion.context(i) for i in (0,1)]

    def test_handwriting_never_erases_and_finishes_every_glyph(self):
        for ctx in self.contexts:
            for writer in ctx[3]:
                self.assertFalse(writer.frames[0].any())
                self.assertGreater(np.count_nonzero(writer.mask),500)
                np.testing.assert_array_equal(writer.frames[-1],writer.mask)
                for left,right in zip(writer.frames,writer.frames[1:], strict=False):
                    self.assertTrue(np.all(right>=left),'Previously written ink disappeared')
                    self.assertTrue(np.all(right<=writer.mask),'Ink escaped the intended glyph')
                for x in range(0,writer.width-14,78):
                    self.assertTrue(writer.mask[:,x:x+78].any(),'A Chinese glyph is missing')

    def test_writing_and_drawing_pens_do_not_overlap(self):
        for scene,ctx in enumerate(self.contexts):
            trace=json.loads((motion.REVIEW/f'{motion.SCENES[scene]}-pen-trace.json').read_text())
            for i,(start,end) in enumerate(ctx[1]):
                self.assertGreaterEqual(end-start,.7)
                next_start=ctx[0][i+1]['draw_start_ms']/1000 if i<4 else 29.35
                self.assertLess(end,next_start)
                self.assertFalse(any(r['visible'] and start<=r['frame']/60<end for r in trace))

    def test_added_elements_stay_out_of_subtitle_lane(self):
        for scene,ctx in enumerate(self.contexts):
            source=np.array(Image.open(motion.REVIEW.parent.parent/f'{motion.SCENES[scene]}.png').convert('RGB'))
            for start,end in ctx[1]:
                for time in (start,(start+end)/2,end):
                    result=motion.compose(source,scene,time,ctx)
                    self.assertTrue(np.all(result[920:]==motion.PAPER))

    def test_circuit_labels_follow_evidence_and_completed_regions(self):
        overlay=motion.overlay
        candidates=json.loads(overlay.RC_REPORT.read_text(encoding='utf-8'))['candidates']
        specs=overlay.circuit_annotations(0)
        strings=[s['text'] for s in specs]
        for row in candidates:
            self.assertIn(f"R1 {row['r1_ohm']*1000:g} mΩ",strings)
            self.assertIn(f"C1 {row['c1_f']:g} F",strings)
        cfg=json.loads(overlay.OPAMP_CONFIG.read_text(encoding='utf-8'))
        strings=[s['text'] for s in overlay.circuit_annotations(1)]
        self.assertIn(f"SR = {cfg['slew_v_s']/1e6:g} V/μs（模型）",strings)
        for scene in (0,1):
            blank=np.full((1080,1920,3),motion.PAPER,dtype=np.uint8)
            np.testing.assert_array_equal(overlay.annotate_circuits(blank,scene,0),blank)
            for item in overlay.circuit_annotations(scene):
                h,w,_=overlay.label(item['text'],item['size'],item['color']).shape
                self.assertGreaterEqual(item['x'],0)
                self.assertLessEqual(item['x']+w,1920)
                self.assertGreaterEqual(item['y'],0)
                self.assertLessEqual(item['y']+h,920)
                trace=json.loads((motion.REVIEW/f'{motion.SCENES[scene]}-pen-trace.json').read_text())
                row=next(r for r in self.contexts[scene][0]
                         if r['draw_start_ms']/1000<=item['start']<=r['draw_end_ms']/1000)
                self.assertFalse(any(p['visible'] and item['start']<=p['frame']/60<=row['draw_end_ms']/1000
                                     for p in trace))
            result=overlay.annotate_circuits(blank,scene,29)
            self.assertGreater(np.count_nonzero(result!=blank),1000)
            self.assertTrue(np.all(result[920:]==motion.PAPER))

    def test_camera_hides_labels_for_cropped_out_waveforms(self):
        blank=np.full((1080,1920,3),motion.PAPER,dtype=np.uint8)
        result=motion.overlay.annotate_circuits(blank,1,29,(0,326,1240,920))
        # The 1 kHz trace lies above this crop, so its label must not caption the 10 kHz trace.
        self.assertTrue(np.all(result[180:220,130:560]==motion.PAPER))
        self.assertTrue(np.any(result[370:410,130:560]!=motion.PAPER))


if __name__=='__main__':
    unittest.main()
