"""Portrait lock: exhaustively-locked JSON portrait prompt + de-slop audit.

Pins the schema floor and key order, absence locking mirrored into
negative_prompt, drift-axis counter-steering (LABEL constraints +
model-default negatives), medium-matched post-processing, and the
deslop checker's flag classes.
"""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from promptforge.character import (PORTRAIT_SCHEMA_KEYS, portrait_deslop_check,
                                   portrait_lock, portrait_lock_summary,
                                   portrait_lock_to_json)


def _lock(**overrides):
    spec = {"name": "Lin Xiao"}
    spec.update(overrides)
    return portrait_lock(spec)


def test_schema_keys_in_order():
    lock = _lock()
    assert list(lock.keys()) == list(PORTRAIT_SCHEMA_KEYS)
    assert lock["prompt_id"] == "lin_xiao_locked_v1"
    assert lock["prompt_language"] == "en"
    for section in ("face", "hair", "outfit", "camera", "generation_params"):
        assert isinstance(lock[section], dict) and lock[section]
    assert set(lock["face"]) >= {"skin", "eyes", "eyebrows", "nose",
                                 "mouth", "makeup", "ears"}
    assert set(lock["outfit"]) >= {"top", "bottom", "belt", "shoes"}


def test_prompt_id_version_and_missing_name():
    assert portrait_lock({"name": "A B"}, version=3)["prompt_id"] == "a_b_locked_v3"
    with pytest.raises(ValueError):
        portrait_lock({})
    with pytest.raises(ValueError):
        portrait_lock({"name": "  "})


def test_defaults_lock_absences_and_mirror_into_negatives():
    lock = _lock()
    assert lock["accessories"]["glasses"] == "none"
    assert lock["accessories"]["headwear"] == "none"
    assert lock["accessories"]["bag"] == "none"
    assert lock["jewelry"]["earrings"] == "none"
    assert lock["body_marks"]["tattoos"] == "none"
    assert lock["body_marks"]["scars"] == "none"
    assert lock["scene"]["props"] == "none"
    negatives = " ".join(lock["negative_prompt"]).lower()
    for word in ("glasses", "hat", "earrings", "bag", "tattoos", "scars",
                 "props", "oversharpened", "poreless", "perfect symmetry",
                 "stock photo", "illustration", "3d render", "watermark"):
        assert word in negatives


def test_supplied_earrings_leave_negatives():
    lock = _lock(jewelry={"earrings": "1 silver stud, hex #C0C0C0, 3 mm, left earlobe"})
    assert "3 mm" in lock["jewelry"]["earrings"]
    negatives = " ".join(lock["negative_prompt"]).lower()
    assert "earrings" not in negatives


def test_deviations_produce_label_constraints_and_default_negatives():
    lock = _lock(deviations=[
        {"label": "eyes",
         "constraint": "keep monolid eyes with crease height 0 mm",
         "default": "big round double-eyelid eyes, aegyo sal"},
        {"label": "BODY",
         "constraint": "keep the slim straight frame, waist 68 cm",
         "default": "curvy hourglass body"},
    ])
    constraints = lock["critical_constraints"]
    assert constraints[0].startswith("EYES:")
    assert "monolid" in constraints[0]
    assert constraints[1].startswith("BODY:")
    assert constraints[-1].startswith("MEDIUM:")
    assert "unretouched phone photo" in constraints[-1]
    negatives = " ".join(lock["negative_prompt"])
    assert "big round double-eyelid eyes" in negatives
    assert "curvy hourglass body" in negatives


def test_medium_variants_change_post_processing():
    video = _lock(medium="phone selfie video frame grab")
    assert "50 percent" in video["post_processing"]["step_1"]
    assert "JPEG quality 80" in video["post_processing"]["step_3"]
    assert video["style"]["medium"] == "real photograph: phone selfie video frame grab"

    film = _lock(medium="film scan")
    assert "film grain" in film["post_processing"]["step_1"]
    assert "halation" in film["post_processing"]["step_2"]
    assert "JPEG quality 90" in film["post_processing"]["step_3"]

    dslr = _lock(medium="DSLR still")
    assert "75 percent" in dslr["post_processing"]["step_2"]
    assert "JPEG quality 88" in dslr["post_processing"]["step_3"]

    phone = _lock(medium="phone photo")
    assert "JPEG quality 85" in phone["post_processing"]["step_3"]
    assert phone["post_processing"] != video["post_processing"]


def test_generation_params_and_sharpness_locks():
    lock = _lock()
    gen = lock["generation_params"]
    assert gen["guidance_scale"] == 4
    assert gen["steps"] == 28
    assert gen["sampler"] == "DPM++ 2M Karras"
    assert isinstance(gen["seed"], int)
    assert "does not exist" in gen["note_to_model"]
    assert "no sharpening" in lock["camera"]["sharpness"]
    assert "low micro-contrast" in lock["camera"]["sharpness"]


def test_extra_keys_merge_without_breaking_order():
    lock = _lock(custom_section={"note": "locked extra"}, hair={"extra_field": "3 mm"})
    keys = list(lock.keys())
    assert keys[:len(PORTRAIT_SCHEMA_KEYS)] == list(PORTRAIT_SCHEMA_KEYS)
    assert lock["custom_section"] == {"note": "locked extra"}
    assert lock["hair"]["extra_field"] == "3 mm"


def test_deslop_passes_builder_output():
    for medium in ("phone photo", "phone selfie video frame grab",
                   "film scan", "DSLR still"):
        result = portrait_deslop_check(_lock(medium=medium))
        assert result["ok"], result["issues"]


def _fields(result):
    return {issue["field"] for issue in result["issues"]}


def test_deslop_flags_age_range():
    lock = _lock()
    lock["subject"]["apparent_age"] = "20-30 years old"
    result = portrait_deslop_check(lock)
    assert not result["ok"]
    assert "subject.apparent_age" in _fields(result)


def test_deslop_flags_or_alternative():
    lock = _lock()
    lock["face"]["eyes"]["iris_color"] = "blue or green eyes"
    result = portrait_deslop_check(lock)
    assert not result["ok"]
    assert "face.eyes.iris_color" in _fields(result)


def test_deslop_flags_natural_looking():
    lock = _lock()
    lock["face"]["skin"]["texture"] = "natural-looking skin"
    result = portrait_deslop_check(lock)
    assert not result["ok"]
    assert "face.skin.texture" in _fields(result)


def test_deslop_flags_missing_glasses_lock():
    lock = _lock()
    del lock["accessories"]["glasses"]
    result = portrait_deslop_check(lock)
    assert not result["ok"]
    assert "accessories.glasses" in _fields(result)


def test_deslop_flags_booster_in_positive_field():
    lock = _lock()
    lock["style"]["overall_vibe"] = "8K masterpiece portrait"
    result = portrait_deslop_check(lock)
    assert not result["ok"]
    assert "style.overall_vibe" in _fields(result)


def test_deslop_flags_color_without_hex():
    lock = _lock()
    lock["hair"]["color"] = "brown"
    result = portrait_deslop_check(lock)
    assert not result["ok"]
    assert "hair.color" in _fields(result)


def test_deslop_flags_guidance_drift():
    lock = _lock()
    lock["generation_params"]["guidance_scale"] = 7.5
    result = portrait_deslop_check(lock)
    assert not result["ok"]
    assert "generation_params.guidance_scale" in _fields(result)


def test_deslop_flags_none_absent_from_negatives():
    lock = _lock()
    lock["negative_prompt"] = [
        line for line in lock["negative_prompt"] if "glasses" not in line]
    result = portrait_deslop_check(lock)
    assert not result["ok"]
    assert "accessories.glasses" in _fields(result)


def test_json_roundtrip_and_summary():
    lock = _lock()
    parsed = json.loads(portrait_lock_to_json(lock))
    assert parsed["prompt_id"] == lock["prompt_id"]
    assert list(parsed.keys()) == list(PORTRAIT_SCHEMA_KEYS)
    summary = portrait_lock_summary(lock)
    assert "lin_xiao_locked_v1" in summary
    assert "phone photo" in summary
    assert "deslop: PASS" in summary
    broken = copy.deepcopy(lock)
    broken["generation_params"]["steps"] = 50
    assert "FAIL" in portrait_lock_summary(broken)
