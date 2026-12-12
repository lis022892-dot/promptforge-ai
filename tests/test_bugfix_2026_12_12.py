"""Bugfix regressions from the 2026-12-12 full-project audit.

1. shotspec: non-finite / absurd seconds and bpm used to hang
   forever (``--bpm inf`` -> zero beat interval, infinite loop),
   OOM (``--bpm 1000000`` -> 133k beats, huge seconds -> millions
   of segments), or silently emit a NaN beat map (``--bpm nan``,
   which also produced invalid JSON). All must raise ValueError,
   which the CLI already maps to exit 2 and MCP to an error reply.
2. realism physics_spec: nan/inf/negative gravity scale and
   nan friction/damping silently produced nonsense physics text
   (``gravity xnan``) and invalid JSON values.
3. CLI lint-prompt / compare / realism --prompt: bad paths and
   out-of-range numbers escaped as raw tracebacks instead of the
   ``promptforge: ...`` + exit 2 every sibling command produces.
"""
from __future__ import annotations

import math

import pytest

from promptforge.cli import main
from promptforge.realism import physics_spec
from promptforge.shotspec import beat_times, shot_spec

INF = float("inf")
NAN = float("nan")


@pytest.mark.parametrize("seconds", [INF, NAN, 3601, 99999])
def test_shot_spec_rejects_absurd_seconds(seconds):
    with pytest.raises(ValueError):
        shot_spec("girl selfie", seconds)


@pytest.mark.parametrize("bpm", [INF, NAN, 0, -120, 1001, 1_000_000])
def test_shot_spec_rejects_absurd_bpm(bpm):
    with pytest.raises(ValueError):
        shot_spec("girl selfie", 8, bpm=bpm)


def test_shot_spec_normal_values_still_work():
    spec = shot_spec("girl selfie", 8, bpm=115)
    assert len(spec["segments"]) == 18
    assert spec["beat_map"]["bpm"] == 115


@pytest.mark.parametrize("bpm,seconds", [(INF, 8), (NAN, 8), (120, INF),
                                         (120, NAN), (1e9, 8)])
def test_beat_times_rejects_non_finite_and_floods(bpm, seconds):
    with pytest.raises(ValueError):
        beat_times(bpm, seconds)


def test_beat_times_normal():
    assert beat_times(120, 2) == [0.0, 0.5, 1.0, 1.5, 2.0]


@pytest.mark.parametrize("gravity", [INF, NAN, -5])
def test_physics_spec_rejects_absurd_gravity(gravity):
    with pytest.raises(ValueError):
        physics_spec(gravity)


@pytest.mark.parametrize("kwargs", [{"friction": NAN},
                                    {"friction": INF},
                                    {"linear_damping": NAN},
                                    {"angular_damping": -0.1}])
def test_physics_spec_rejects_absurd_coefficients(kwargs):
    with pytest.raises(ValueError):
        physics_spec("earth", **kwargs)


def test_physics_spec_normal_values_still_work():
    spec = physics_spec(0)
    assert spec["gravity_scale"] == 0.0
    assert math.isfinite(spec["friction"])


def test_cli_shotspec_bad_bpm_exits_2(capsys):
    assert main(["shotspec", "girl selfie", "--bpm", "inf"]) == 2
    assert "bpm must be positive" in capsys.readouterr().err


def test_cli_lint_prompt_missing_file_exits_2(capsys):
    assert main(["lint-prompt", "/nonexistent/prompt.txt"]) == 2
    assert "cannot read" in capsys.readouterr().err


def test_cli_compare_out_of_range_exits_2(capsys):
    assert main(["compare", "cat", "--seconds", "0"]) == 2
    assert main(["compare", "cat", "--shots", "999"]) == 2
    capsys.readouterr()


def test_cli_realism_missing_prompt_file_exits_2(capsys):
    assert main(["realism", "makeup", "--prompt",
                 "/nonexistent/prompt.txt"]) == 2
    assert "cannot read" in capsys.readouterr().err
