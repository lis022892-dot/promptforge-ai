"""v1.8 genre expansion: 16 new packs (32 total), chosen by
creator-demand evidence (short-drama volume, pet/ASMR medians,
history long-form RPM, beauty/fitness commerce categories, our own
三国 history series). Every new genre must detect bilingually,
build a full-score cinematic prompt, carry a narrative seed and a
shot-card rig, and produce a valid storyboard."""
import pytest

from promptforge.auto import grade_plan, resolve_genre
from promptforge.cinematic import GENRE_PACKS, build_cinematic_prompt, lint_prompt
from promptforge.core import GENRES, detect_genre, make_storyboard, validate_state_chain
from promptforge.narrative import _GENRE_SEEDS
from promptforge.shotcard import GENRE_RIGS, build_shot_card

NEW_GENRES = ["history", "drama", "pets", "asmr", "beauty", "wuxia",
              "fitness", "knowledge", "mystery", "scifi", "home", "cars",
              "music", "nature", "workplace", "gaming"]

DETECTION_CASES = [
    ("三国谋士夜观星象定下火攻之计", "history"),
    ("a Tang dynasty general reads a campaign map", "history"),
    ("被赶出豪门的她三年后逆袭归来", "drama"),
    ("a micro drama about a hidden heir", "drama"),
    ("我家猫咪偷吃小鱼干", "pets"),
    ("a kitten discovers a sun patch", "pets"),
    ("解压的牛奶浪慢动作", "asmr"),
    ("rain sounds and slow tea pouring for sleep", "asmr"),
    ("新手化妆教程，五分钟出门妆", "beauty"),
    ("a skincare routine in morning light", "beauty"),
    ("白衣剑客在竹林决斗", "wuxia"),
    ("a wuxia swordsman crosses a misty bridge", "wuxia"),
    ("健身房深蹲突破平台期", "fitness"),
    ("a morning yoga workout by the window", "fitness"),
    ("口播讲清一个认知误区", "knowledge"),
    ("a talking head explainer on compound interest", "knowledge"),
    ("密室案件，线索指向管家", "mystery"),
    ("a whodunit in a locked library", "mystery"),
    ("星舰穿越小行星带", "scifi"),
    ("a spaceship crew sees an alien planet", "scifi"),
    ("小户型房间改造前后对比", "home"),
    ("a studio room makeover in one weekend", "home"),
    ("跑车山路自驾", "cars"),
    ("driving a classic car along the coast road", "cars"),
    ("乐队现场演出一首新歌", "music"),
    ("a singer performs under stage lights", "music"),
    ("雪山草原的极光之夜", "nature"),
    ("wildlife in a misty forest at dawn", "nature"),
    ("打工人周报汇报翻车", "workplace"),
    ("office life: the meeting that changed everything", "workplace"),
    ("电竞决赛最后一波团战", "gaming"),
    ("a gaming clutch moment on the final round", "gaming"),
]


@pytest.mark.parametrize("idea,want", DETECTION_CASES)
def test_new_genre_bilingual_detection(idea, want):
    got, _ = detect_genre(idea)
    assert got == want, f"{idea!r} -> {got}, want {want}"
    assert resolve_genre(idea) == want


def test_specific_genre_outranks_generic_on_hit_count():
    # 化妆+妆 (beauty, 2 hits) beats 教程 (education, 1 hit)
    assert detect_genre("新手化妆教程，五分钟出门妆")[0] == "beauty"
    # funny+fun (comedy, 2 hits) still beats cat (pets, 1 hit)
    assert detect_genre("a funny cat chef slips on a banana peel")[0] == "comedy"
    # 做菜+菜 (food, 2 hits) beats 教程 (education, 1 hit)
    assert detect_genre("做菜教程：番茄炒蛋")[0] == "food"


@pytest.mark.parametrize("genre", NEW_GENRES)
def test_new_genre_full_surface(genre):
    assert genre in GENRES and genre in GENRE_PACKS
    assert genre in _GENRE_SEEDS, "narrative seed missing"
    assert genre in GENRE_RIGS, "shot-card rig missing"
    out = build_cinematic_prompt("an original scene", genre=genre)
    assert lint_prompt(out)["score"] == 18, genre
    card = build_shot_card("an original scene", genre=genre)
    assert card["genre"] == genre
    board = make_storyboard("an original scene", total_seconds=20, shots=4,
                            genre=genre)
    assert board["genre"] == genre
    assert validate_state_chain(board) == []
    assert board["narrative"]["value_name"] == _GENRE_SEEDS[genre][0]
    assert grade_plan(genre)["mood"] in ("fresh", "nostalgic", "gritty")


def test_genre_tables_stay_in_sync():
    assert set(GENRES) == set(GENRE_PACKS) == set(GENRE_RIGS)
    assert len(GENRES) == 32
    for genre in GENRES:
        assert genre in _GENRE_SEEDS, genre


def test_kishotenketsu_covers_breathing_new_genres():
    from promptforge.narrative import choose_shape
    assert choose_shape("mist over a valley", "nature", 20, 3) == "kishotenketsu"
    assert choose_shape("milk waves settling", "asmr", 20, 3) == "kishotenketsu"
    assert choose_shape("a duel at dawn", "wuxia", 25, 5) == "spine"
