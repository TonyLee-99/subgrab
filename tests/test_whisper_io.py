import wave

import pytest

np = pytest.importorskip("numpy")


def test_read_wav(tmp_path):
    from subgrab.asr.whisper import read_wav

    p = tmp_path / "a.wav"
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(np.array([0, 16384, -32768], dtype=np.int16).tobytes())
    x = read_wav(str(p))
    assert x.dtype == np.float32
    assert list(x) == [0.0, 0.5, -1.0]
