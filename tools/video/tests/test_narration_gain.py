import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def test_beat_gain_balances_level_without_changing_pcm_timing(monkeypatch):
    import assemble
    original=np.array([[.1],[-.2],[.3],[0.]])
    monkeypatch.setattr(assemble,'voice_path',lambda beat,engine: Path('unused.wav'))
    monkeypatch.setattr(assemble.common,'read_wav',lambda path: (original,48000))
    tl={'duration':2.,'beats':[{'start':0.,'voice_gain_db':-6.}, {'start':1.}]}
    bus,n,placed=assemble.build_voice(tl,'kokoro')
    assert n==96000 and placed==2
    assert bus[:4]==pytest.approx(original[:,0]*10**(-6/20))
    assert bus[48000:48004]==pytest.approx(original[:,0])
    assert original[:,0]==pytest.approx([.1,-.2,.3,0.])


@pytest.mark.parametrize('gain',[float('nan'),float('inf'),-50.,5.])
def test_invalid_beat_gain_is_rejected(monkeypatch,gain):
    import assemble
    monkeypatch.setattr(assemble,'voice_path',lambda beat,engine: Path('unused.wav'))
    monkeypatch.setattr(assemble.common,'read_wav',lambda path: (np.ones((4,1))*.1,48000))
    with pytest.raises(ValueError,match='gain'):
        assemble.build_voice({'duration':1.,'beats':[{'start':0.,'voice_gain_db':gain}]},'kokoro')
