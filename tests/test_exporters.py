import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.core import make_storyboard
from promptforge.exporters import to_csv, to_srt


def test_srt_timing():
    b = make_storyboard("a travel vlog in Kyoto", total_seconds=20, shots=4)
    srt = to_srt(b)
    assert "00:00:00,000 --> 00:00:05,000" in srt
    assert "00:00:15,000 --> 00:00:20,000" in srt
    assert srt.count("-->") == 4


def test_csv_rows():
    b = make_storyboard("how to bake bread, a tutorial", total_seconds=30, shots=3)
    rows = to_csv(b).strip().splitlines()
    assert rows[0].startswith("shot,beat,start_s")
    assert len(rows) == 4  # header + 3 shots
    assert b["genre"] == "education"


def test_platform_aspects():
    assert make_storyboard("x", platform="youtube")["aspect_ratio"] == "16:9"
    assert make_storyboard("x", platform="douyin")["aspect_ratio"] == "9:16"
    try:
        make_storyboard("x", platform="nope")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_new_genres():
    assert make_storyboard("新品广告，产品种草")["genre"] == "product"
    assert make_storyboard("a horror ghost story")["genre"] == "horror"
    assert make_storyboard("儿童亲子动画")["genre"] == "kids"
    assert make_storyboard("AI 软件评测")["genre"] == "tech"
