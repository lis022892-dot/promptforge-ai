"""Genre packs are data files (v0.8 template assetisation): the loader
must reproduce exactly the packs the code used to hard-code, and the
index must stay in sync with the files on disk."""
import json
from pathlib import Path

from promptforge.cinematic import GENRE_PACKS, build_cinematic_prompt, lint_prompt

GENRE_DIR = (Path(__file__).resolve().parent.parent
             / "src" / "promptforge" / "data" / "genres")

EXPECTED = {
    "healing", "comedy", "epic", "romance", "product",
    "education", "travel", "horror", "kids", "tech",
    "noir", "cyberpunk", "documentary", "food", "sports", "dance",
    # v1.8 genre expansion (creator-demand evidence)
    "history", "drama", "pets", "asmr", "beauty", "wuxia",
    "fitness", "knowledge", "mystery", "scifi", "home", "cars",
    "music", "nature", "workplace", "gaming",
}


def test_all_thirty_two_packs_loaded_from_data_files():
    assert set(GENRE_PACKS) == EXPECTED
    for name, pack in GENRE_PACKS.items():
        assert len(pack) == 5 and all(pack), name


def test_pack_contents_match_the_original_hard_coded_values():
    tags, flaws, mid, ending, exclusions = GENRE_PACKS["epic"]
    assert "video-game cutscene" in exclusions
    assert tags == "gritty realism | battle-worn world | mythic scale"
    assert "mud on the boots" in flaws
    assert "pushes forward against wind" in mid
    assert "standing small against the vast landscape" in ending


def test_index_matches_files_on_disk():
    index = json.loads((GENRE_DIR / "index.json").read_text(encoding="utf-8"))
    indexed = {e["name"] for e in index["genres"]}
    on_disk = {p.stem for p in GENRE_DIR.glob("*.md")}
    assert indexed == on_disk == set(GENRE_PACKS)
    for entry in index["genres"]:
        assert (GENRE_DIR / entry["file"]).is_file()


def test_every_pack_still_builds_a_full_score_prompt():
    for genre in GENRE_PACKS:
        out = build_cinematic_prompt("an original scene", genre=genre)
        assert lint_prompt(out)["score"] == 18, genre
