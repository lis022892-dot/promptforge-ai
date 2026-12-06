"""Camera anchor cards are data files (same assetisation pattern as
the genre packs): the loader must reproduce exactly the anchors the
code used to hard-code, and the index must stay in sync with the
files on disk."""
import json
from pathlib import Path

from promptforge.cinematic import CAMERAS, build_cinematic_prompt, lint_prompt

CAMERA_DIR = (Path(__file__).resolve().parent.parent
              / "src" / "promptforge" / "data" / "cameras")

EXPECTED = {
    "imax": "simulated IMAX film camera + Panavision C-series lens (35mm focal, f/4 aperture)",
    "alexa": "simulated ARRI Alexa 65 + Cooke S7 lens (40mm focal, f/2.8 aperture)",
    "anamorphic": "simulated Panavision anamorphic lens (50mm focal, f/2.8 aperture), gentle horizontal flare",
    "16mm": "simulated Bolex H16 16mm film camera + Kern Switar lens (25mm focal, f/2.8 aperture), coarse organic grain",
}


def test_all_cameras_loaded_from_data_files_with_original_values():
    assert CAMERAS == EXPECTED


def test_index_matches_files_on_disk():
    index = json.loads((CAMERA_DIR / "index.json").read_text(encoding="utf-8"))
    indexed = {e["name"] for e in index["cameras"]}
    on_disk = {p.stem for p in CAMERA_DIR.glob("*.md")}
    assert indexed == on_disk == set(CAMERAS)
    for entry in index["cameras"]:
        assert (CAMERA_DIR / entry["file"]).is_file()


def test_every_camera_still_builds_a_full_score_prompt():
    for camera in CAMERAS:
        out = build_cinematic_prompt("an original scene", camera=camera)
        assert CAMERAS[camera] in out, camera
        assert lint_prompt(out)["score"] == 10, camera
