"""Narrative beat layer (v1.7): the story spine as data, checked by rules.

Until v1.6 a board carried shots, states and seams — but nothing said
what *changes* across the film. A board could score 18/18 on the
cinematic checklist while every shot showed the same picture at a
different angle ("only images, no change" — the seaside-film lesson).
This module adds the missing layer, deterministically (no LLM
semantics in the core lint, by design):

- Film level: a ``narrative`` block — one story sentence, a shape
  (spine / story_circle / kishotenketsu / single_reversal), want,
  need, obstacle (or reframe for kishotenketsu), stakes, the turn,
  an opening/final image mirror pair, and the hook contract.
- Shot level: beat_role, a McKee value charge (value_name +
  value_before/after in +|-|0), causal_link (therefore/but/and_then),
  info_gap + open_question, setup_ref/payoff_ref, micro_reward times.
- Five deterministic rules N1-N5 (spine completeness, single turn at
  40-75% with a value flip, dead-shot + mirror check, hook gate,
  causality & payoff discipline) scored 0-100 across four dimensions
  next to the 18-item prompt lint. Error findings block auto
  delivery (flagged in the MANIFEST, never silently shipped).

Generation works backwards, the way short-film craft prescribes:
final_image and turn are fixed first, beats are derived from them.
Atmosphere/healing material takes the kishotenketsu branch
（起承转合） — a reframe instead of a forced obstacle. Two-segment
15 s films split at the Gap: segment 1 opens it (setup + want +
obstacle + attempt, ending on the expectation failing), segment 2
closes it (turn + payoff + final_image). The SNAP chain carries the
narrative state (value_charge / want_progress / open_loop) alongside
posture and motion, so a continuation inherits the story state, not
just the body state.

Methods distilled from public craft sources (Story Spine, McKee
value/Gap, Pixar's executable subset, kishotenketsu) and from the
2026-12-07 strengthening research round; all wording and code here
are our own, zero-dependency stdlib.
"""
from __future__ import annotations

import re

SHAPES = ("spine", "story_circle", "kishotenketsu", "single_reversal")
BEAT_ROLES = ("hook", "setup", "want", "attempt", "obstacle", "turn",
              "payoff", "final_image")
CAUSAL_LINKS = ("therefore", "but", "and_then")
VALUE_SIGNS = ("+", "-", "0")
SEGMENTS = ("full", "seg1", "seg2")

# Genres whose films breathe rather than fight: a reframe, not an
# obstacle, carries the turn.
_KISHOTENKETSU_GENRES = {"healing", "travel", "documentary", "romance",
                         "dance", "nature", "asmr"}
_KISHOTENKETSU_CUES = re.compile(
    r"治愈|氛围|日常|海边|咖啡|日出|日落|黄昏|晨光|散步|陪伴|日照金山|"
    r"seaside|coffee|sunset|sunrise|morning light|quiet|calm|stroll|"
    r"golden hour|cafe|café", re.I)

# Per-genre narrative seeds: (value_name, start_sign, goal, obstacle,
# need, stakes, turn). Signs: the value starts at start_sign and the
# turn flips it. Wording is ours; {subject} / {action} fill in.
_GENRE_SEEDS = {
    "epic": ("courage", "-", "to finish the decisive action",
             "the opposing force holds the ground and the first push fails",
             "to stop holding back and commit completely",
             "the moment passes and the ground is lost for good",
             "the committed gesture lands and the ground changes hands"),
    "healing": ("closeness", "-", "one shared, unhurried moment",
                "the moment keeps almost slipping away",
                "to be quietly accompanied, not fixed",
                "the day ends with the distance still between them",
                "a small kindness lands and the distance closes"),
    "romance": ("closeness", "-", "to close a distance that matters",
                "the right words keep arriving one beat too late",
                "to be seen as they are, not as performed",
                "the chance passes and the distance becomes the story",
                "one honest gesture lands and the distance closes"),
    "comedy": ("dignity", "+", "to keep some dignity intact",
               "a small absurdity snowballs past the point of dignity",
               "to be taken seriously for once",
               "the last scrap of dignity goes with it",
               "the absurdity peaks, dignity collapses, and the laugh lands"),
    "horror": ("safety", "+", "to get through this safely",
               "something in the frame is wrong, and it is getting closer",
               "to trust what the eyes already know",
               "whatever is wrong finishes arriving",
               "the wrong thing shows itself and safety is gone"),
    "product": ("desire", "-", "the object to earn its close-up",
                "nothing yet proves the object is worth wanting",
                "proof, not claims — the thing must do its trick",
                "the object stays one more forgettable thing",
                "the object does its trick in close-up and desire lands"),
    "education": ("understanding", "-", "the process to become visible",
                  "the crucial step hides inside the motion",
                  "to see the mechanism, not just the result",
                  "the viewer leaves with the mystery intact",
                  "the hidden step shows itself and the mechanism clicks"),
    "travel": ("arrival", "-", "to truly arrive in this place",
               "the place stays a postcard — pretty and distant",
               "to belong to the place for one moment",
               "the trip ends with the place still unmet",
               "one unguarded moment and the place becomes real"),
    "kids": ("wonder", "-", "to discover what this world holds",
             "the world is bigger than the first guess",
             "to find out by touching, not by being told",
             "the discovery stays just out of reach",
             "the discovery lands and the world gets bigger and kinder"),
    "tech": ("capability", "-", "the tool to do the thing it promises",
             "the promise is still only words on a screen",
             "visible proof on real work, not a demo pose",
             "the tool stays a claim nobody believes",
             "the tool does the thing, visibly, and the claim becomes fact"),
    "noir": ("certainty", "-", "to know what is really going on",
             "the city watches back and every answer breeds a question",
             "one fact that does not move",
             "the suspicion hardens into the only truth left",
             "one fact lands and the suspicion has a name"),
    "cyberpunk": ("control", "-", "to get through the signal flood intact",
                  "the city overloads every sense at once",
                  "one clear channel through the noise",
                  "the noise wins and the thread is lost",
                  "one channel cuts through and control comes back"),
    "documentary": ("witness", "-", "to stay while reality unfolds",
                    "the decisive moment refuses to announce itself",
                    "patience — the camera must not flinch first",
                    "the moment passes unwitnessed",
                    "reality does the thing it was always going to do, on camera"),
    "food": ("craft", "-", "hands to make something worth tasting",
             "the craft hides in timing nobody can see",
             "the exact second where raw becomes ready",
             "the dish misses its moment",
             "the timing lands and the craft becomes visible"),
    "sports": ("victory", "-", "effort to meet resistance and win",
               "the resistance is at full speed and not slowing",
               "one more gear than the body thinks it has",
               "the contest ends with the resistance unbeaten",
               "the extra gear engages and the contest turns"),
    "dance": ("expression", "-", "the choreography to say what words cannot",
              "the phrase has not yet found its accent",
              "the body to finish the sentence the music started",
              "the music ends with the sentence unfinished",
              "the phrase lands on the accent and the sentence completes"),
    "history": ("legacy", "-", "one decision to outlive its maker",
             "the era's machinery grinds against a single person's plan",
             "to be remembered for the right reason",
             "the name is erased from the record",
             "the decision lands and the record bends around it"),
    "drama": ("status", "-", "the table to turn in one scene",
             "the other side holds every card and knows it",
             "to be underestimated one last time",
             "the humiliation becomes permanent",
             "one revealed fact flips who holds the power"),
    "pets": ("belonging", "-", "the small creature to claim its place",
             "the house keeps treating it as a guest",
             "one spot that is unmistakably its own",
             "the spot is taken and the day resets",
             "the creature settles and the house rearranges around it"),
    "asmr": ("calm", "-", "the senses to slow down to the material's pace",
             "the material resists and the sound stays rough",
             "one unbroken stretch of pure sensation",
             "the spell breaks and tension returns",
             "the texture gives way and the sound turns smooth"),
    "beauty": ("confidence", "-", "the mirror to agree with the intention",
             "one detail keeps reading wrong in the light",
             "to look like herself on her best day, not someone else",
             "the look collapses back into ordinary",
             "the last detail lands and the face in the mirror changes"),
    "wuxia": ("honour", "-", "the debt of honour to be settled cleanly",
             "the code of the jianghu forbids the easy way out",
             "to win without becoming what he fights",
             "the name is stained beyond washing",
             "one restrained strike settles it and the code holds"),
    "fitness": ("strength", "-", "the body to do today what it could not last week",
             "the sticking point arrives right on schedule",
             "proof the work is working",
             "the plateau becomes the verdict",
             "one clean rep past the old limit rewrites the verdict"),
    "knowledge": ("clarity", "-", "one fuzzy belief to become a usable fact",
             "the obvious explanation is the wrong one",
             "the mechanism, not another slogan",
             "the viewer keeps the wrong model",
             "the evidence lands and the model flips"),
    "mystery": ("truth", "-", "the scattered facts to form one line",
             "every witness tells a cleaner story than the room does",
             "the one detail that cannot lie",
             "the wrong person carries the blame",
             "the overlooked detail clicks and the line draws itself"),
    "scifi": ("survival", "+", "to get through the engineered vastness intact",
             "the machine's logic does not include mercy",
             "one human-scale decision the system cannot make",
             "the vastness closes over the small figure",
             "the small decision reroutes the machine"),
    "home": ("home", "-", "the room to finally fit the life lived in it",
             "the space fights every plan drawn for it",
             "one corner that works exactly as imagined",
             "the room stays a compromise forever",
             "the key piece lands and the whole room reorganises"),
    "cars": ("freedom", "-", "the road to open up and stay open",
             "traffic, weather and the machine's own limits conspire",
             "one stretch where driver and machine agree",
             "the journey ends as mere transport",
             "the road clears and the machine answers"),
    "music": ("release", "-", "the song's feeling to become visible",
             "the performance stays careful when the song is not",
             "one unguarded moment on the downbeat",
             "the song ends and nothing was risked",
             "the chorus lands and the performer lets go"),
    "nature": ("awe", "-", "the place to reveal its true scale",
             "weather and distance keep the reveal withheld",
             "one moment of unobstructed vastness",
             "the place stays a postcard",
             "the light breaks and the scale lands all at once"),
    "workplace": ("recognition", "-", "the work to be seen for what it is",
             "the system rewards the appearance over the substance",
             "one moment where the real work speaks",
             "another cycle of invisible effort",
             "the honest sentence lands and the room recalibrates"),
    "gaming": ("mastery", "-", "the impossible play to come off once",
             "the opponent reads every habit the player has",
             "one move outside the pattern",
             "the streak ends as a lesson",
             "the off-pattern play lands and the match flips"),
    "general": ("change", "-", "one clear change to happen on screen",
                "the first attempt does not work",
                "the thing underneath the want, named honestly",
                "nothing changes and the film is only pictures",
                "the change lands and the final image means something new"),
}

_ROLE_REWARDS = {
    "hook": "the striking first image lands",
    "setup": "the world reads in one clear image",
    "want": "the goal becomes visible",
    "attempt": "a small step lands",
    "obstacle": "the problem sharpens — the stakes are clear",
    "turn": "the reversal lands",
    "payoff": "the promised emotion arrives",
    "final_image": "the mirrored final frame lands",
}

_ROLE_GAP = {"hook": 0.8, "setup": 0.6, "want": 0.7, "attempt": 0.6,
             "obstacle": 0.9, "turn": 0.3, "payoff": 0.1, "final_image": 0.0}


def _tokens(text: str) -> set[str]:
    """Content tokens for similarity/mirror checks: EN words (>=3
    chars, stopwords dropped) + CJK bigrams. Deterministic."""
    text = (text or "").lower()
    stop = {"the", "and", "with", "from", "that", "this", "into", "one",
            "for", "are", "its", "her", "his", "she", "him", "they"}
    words = {w for w in re.findall(r"[a-z][a-z'-]{2,}", text)
             if w not in stop}
    cjk = re.findall(r"[一-鿿]", text)
    words |= {"".join(p) for p in zip(cjk, cjk[1:])}
    return words


def text_similarity(a: str, b: str) -> float:
    """Jaccard similarity of content tokens, 0..1."""
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def choose_shape(idea: str, genre: str, total_seconds: float,
                 shots: int) -> str:
    """Shape by material and duration, not by habit."""
    if genre in _KISHOTENKETSU_GENRES or _KISHOTENKETSU_CUES.search(idea or ""):
        return "kishotenketsu"
    if total_seconds <= 12 or shots <= 2:
        return "single_reversal"
    if total_seconds >= 40 and shots >= 7:
        return "story_circle"
    return "spine"


def _flip(sign: str) -> str:
    return "+" if sign == "-" else "-"


def _assign_roles(n: int, mids: list[float], shape: str,
                  segment: str, turn_done: bool) -> list[str]:
    """Beat roles per shot. The turn is placed by film position
    (midpoint nearest 55%), never by template habit alone."""
    if n == 1:
        return ["hook"]
    if segment == "seg1":
        roles = ["hook"]
        pre = ["want", "obstacle"]
        for i in range(1, n):
            roles.append(pre[i - 1] if i - 1 < len(pre) else "attempt")
        return roles
    if segment == "seg2":
        if turn_done:
            roles = ["attempt"] + ["payoff"] * max(0, n - 2) + ["final_image"]
        else:
            roles = ["turn"] + ["payoff"] * max(0, n - 2) + ["final_image"]
        return roles[:n] if n > 1 else ["turn"]
    if n == 2:
        return ["hook", "turn"]
    if n == 3:
        return ["hook", "obstacle", "turn"] if shape != "kishotenketsu" \
            else ["hook", "setup", "turn"]
    # n >= 4: hook first, final_image last, turn by position.
    turn_idx = min(range(1, n - 1), key=lambda i: abs(mids[i] - 0.55))
    roles = ["attempt"] * n
    roles[0] = "hook"
    roles[-1] = "final_image"
    roles[turn_idx] = "turn"
    pre = [i for i in range(1, turn_idx)]
    if shape == "kishotenketsu":
        seq = ["setup", "attempt", "attempt"]
    else:
        seq = ["want", "obstacle", "attempt", "attempt"]
    for k, i in enumerate(pre):
        roles[i] = seq[k] if k < len(seq) else "attempt"
    if shape != "kishotenketsu" and pre and "obstacle" not in roles:
        roles[pre[-1]] = "obstacle"
    for i in range(turn_idx + 1, n - 1):
        roles[i] = "payoff"
    return roles


def _causal_for(role: str, prev_role: str, index: int) -> str:
    if index == 0:
        return "therefore"
    if role == "obstacle":
        return "but"
    if role == "turn":
        return "but"
    if role == "setup":
        return "therefore"
    return "therefore"


def build_narrative(idea: str, genre: str, subject: str, action: str,
                    beats: list[str], starts: list[float],
                    durations: list[float], total_seconds: float,
                    segment: str = "full",
                    inherited: dict | None = None,
                    prev_seconds: float = 0.0) -> tuple[dict, list[dict]]:
    """Build the film-level narrative block + per-shot narrative
    fields. Works backwards: final_image and turn first, beats after.
    ``inherited`` is the previous segment's narrative (seg2)."""
    n = len(beats)
    mids = [(starts[i] + durations[i] / 2) / total_seconds
            if total_seconds else 0.0 for i in range(n)]
    seed = _GENRE_SEEDS.get(genre, _GENRE_SEEDS["general"])
    value_name, start_sign, goal, obstacle, need, stakes, turn_text = seed
    _verbs = {"rides", "walks", "runs", "duels", "watches", "drinks",
              "shares", "juggles", "dances", "sings", "plays",
              "carries", "holds", "looks", "stands", "sits"}
    _sw = []
    for _w in subject.split()[:6]:
        if _w.lower().strip(",") in _verbs:
            break
        _sw.append(_w)
    short_subject = " ".join(_sw[:4]) or "the subject"

    if inherited:
        narrative = dict(inherited)
        shape = narrative.get("shape", "spine")
        value_name = narrative.get("value_name", value_name)
        start_sign = narrative.get("value_start", start_sign)
        turn_done = bool(narrative.get("turn_done"))
        segment = "seg2"
    else:
        shape = choose_shape(idea, genre, total_seconds, n)
        turn_done = False
        # --- backwards design: final image + turn first ---------------
        if shape == "kishotenketsu":
            reframe = (f"the same scene, re-read: what looked ordinary "
                       f"was the point all along")
            kisho_turn = ("one detail already in frame changes meaning "
                          "— the light, a gesture, a sound the viewer "
                          "has been seeing without seeing")
            final_image = (f"{short_subject} in the same place, now seen "
                           f"clearly — the ordinary moment glowing with "
                           f"the meaning it had from the start")
            opening_image = (f"{short_subject} in an ordinary moment, "
                             f"nothing yet asking to be noticed")
            turn_text = kisho_turn
        else:
            final_image = (f"{short_subject} after the change — "
                           f"{turn_text.split(' and ')[-1]}, the opening "
                           f"framing re-read with new meaning")
            opening_image = (f"{short_subject} before the change — "
                             f"{goal}, not yet earned")
        _subj4 = short_subject
        if shape == "kishotenketsu":
            story_sentence = (f"{_subj4}: an ordinary moment turns — "
                              f"{' '.join(reframe.split(': ')[-1].split()[:6])}")
        else:
            story_sentence = (
                f"{_subj4} wants {' '.join(goal.split()[:4])}, but "
                f"{' '.join(obstacle.split()[:4])} — until "
                f"{' '.join(turn_text.split()[:4])}")
        story_sentence = _fit_sentence(story_sentence, 60)
        narrative = {
            "story_sentence": story_sentence,
            "shape": shape,
            "value_name": value_name,
            "value_start": start_sign,
            "want": f"{short_subject} wants {goal}",
            "need": f"underneath, {short_subject} needs {need}",
            "stakes": f"if it fails, {stakes}",
            "turn": turn_text,
            "opening_image": opening_image,
            "final_image": final_image,
            "turn_done": False,
            "segment": segment,
        }
        if shape == "kishotenketsu":
            narrative["reframe"] = reframe
            narrative["obstacle"] = ""
        else:
            narrative["obstacle"] = obstacle
            narrative["reframe"] = ""

    roles = _assign_roles(n, mids, shape, segment, turn_done)
    turn_idx = roles.index("turn") if "turn" in roles else None
    if n == 1:
        turn_idx = 0
    payoff_idx = None
    for i, r in enumerate(roles):
        if r in ("payoff", "final_image"):
            payoff_idx = i
            break
    if payoff_idx is None and turn_idx is not None:
        payoff_idx = turn_idx

    open_loop = (f"will {short_subject} {goal}?"
                 if shape != "kishotenketsu" else
                 f"what is this ordinary moment really about?")
    if not inherited:
        narrative["hook"] = {
            "type": "mid_action",
            "open_loop": open_loop,
            "close_beat": (payoff_idx + 1) if payoff_idx is not None else n,
            "first_frame_mid_action": True,
        }
    else:
        open_loop = (narrative.get("hook") or {}).get("open_loop", open_loop)
        # Segment 2 closes the loop segment 1 opened: repoint the
        # close beat at this segment's payoff shot.
        narrative["hook"] = dict(narrative.get("hook") or {})
        narrative["hook"]["close_beat"] = (
            (payoff_idx + 1) if payoff_idx is not None else n)

    flipped = _flip(start_sign)
    # A segment after the turn lives on the flipped side of the value.
    chain_start = flipped if (inherited and turn_done) else start_sign
    fields: list[dict] = []
    setup_done = False
    for i, role in enumerate(roles):
        is_turn = (i == turn_idx)
        before = flipped if (turn_idx is not None and i > turn_idx) else chain_start
        after = flipped if (turn_idx is not None and i >= turn_idx) else chain_start
        if segment == "seg1":
            before = after = start_sign
        progress = _want_progress(i, n, turn_idx, segment)
        gap = _ROLE_GAP.get(role, 0.5)
        question = ""
        if role in ("hook", "want", "obstacle", "attempt", "setup"):
            question = open_loop
        elif role == "turn":
            question = "the answer is arriving — watch it land"
        reward_times = _reward_times(starts[i], durations[i])
        setup_ref = ""
        payoff_ref = ""
        _inherited_setups = bool(inherited and narrative.get("setups"))
        if not setup_done and (role in ("want", "obstacle", "setup", "hook")
                               or (segment == "seg2" and not _inherited_setups)) \
                and (segment != "seg2" or not _inherited_setups):
            setup_ref = "S1"
            setup_done = True
        if i == payoff_idx and segment != "seg1":
            payoff_ref = "S1"
        fields.append({
            "beat_role": role,
            "value_name": value_name,
            "value_before": before,
            "value_after": after,
            "causal_link": _causal_for(role, roles[i - 1] if i else "", i),
            "info_gap": gap,
            "open_question": question,
            "setup_ref": setup_ref,
            "payoff_ref": payoff_ref,
            "micro_reward": _ROLE_REWARDS.get(role, ""),
            "micro_reward_times": reward_times,
            "obstacle_intro": bool(i == 0 and shape != "kishotenketsu"
                                   and segment != "seg2"),
            "want_progress": progress,
        })
    if segment == "seg1":
        narrative["turn_done"] = False
        narrative["segment"] = "seg1"
    elif turn_idx is not None:
        narrative["turn_done"] = True
    if segment == "seg2":
        narrative["segment"] = "seg2"
        narrative["prev_seconds"] = prev_seconds
        narrative["film_seconds"] = prev_seconds + total_seconds
    if turn_idx is not None:
        narrative["turn_shot"] = turn_idx + 1
    elif not narrative.get("turn_shot"):
        narrative["turn_shot"] = None
    # Setups planted so far travel with the narrative, so segment 2's
    # payoff is earned by segment 1's plant (N5 reads this list).
    planted = {f["setup_ref"] for f in fields if f["setup_ref"]}
    narrative["setups"] = sorted(
        planted | set(narrative.get("setups") or []))
    return narrative, fields


def _want_progress(i: int, n: int, turn_idx: int | None,
                   segment: str) -> float:
    if segment == "seg1":
        return round(0.1 + 0.35 * (i + 1) / max(n, 1), 2)
    if turn_idx is None:
        return round((i + 1) / max(n, 1), 2)
    if i < turn_idx:
        return round(0.1 + 0.35 * (i + 1) / (turn_idx + 1), 2)
    if i == turn_idx:
        return 0.7
    return round(0.7 + 0.3 * (i - turn_idx) / max(n - turn_idx, 1), 2)


def _reward_times(start: float, seconds: float) -> list[float]:
    first = round(start + min(1.2, seconds * 0.25), 2)
    times = [first]
    t = first
    while start + seconds - t > 5.0:
        t = round(t + 4.5, 2)
        times.append(t)
    return times


def sentence_units(text: str) -> int:
    """Length in retell units: one CJK character = 1, one English
    word = 3. The 60-unit cap is one breath a stranger can retell —
    60 Chinese chars or about 20 English words."""
    text = text or ""
    cjk = len(re.findall(r"[一-鿿]", text))
    words = len(re.findall(r"[A-Za-z][A-Za-z'-]*", text))
    return cjk + 3 * words


def _fit_sentence(text: str, limit: int = 60) -> str:
    text = " ".join(text.split())
    while sentence_units(text) > limit and " " in text:
        text = text.rsplit(" ", 1)[0].rstrip(" ,;:—-")
    return text


def retell_sentence(narrative: dict) -> str:
    """The stranger-retell sentence, assembled from the spine fields —
    the acceptance station compares the finished film against it."""
    if not narrative:
        return ""
    if narrative.get("shape") == "kishotenketsu":
        return (f"{narrative.get('want', '')}; then the scene reframes: "
                f"{narrative.get('reframe', '')}; it ends on "
                f"{narrative.get('final_image', '')}.")
    return (f"{narrative.get('want', '')}, but "
            f"{narrative.get('obstacle', '')}; then "
            f"{narrative.get('turn', '')}; it ends on "
            f"{narrative.get('final_image', '')}.")


# ---------------------------------------------------------------------------
# N1-N5 checks
# ---------------------------------------------------------------------------

def _finding(rule: str, severity: str, message: str,
             shot: int | None = None) -> dict:
    f = {"rule": rule, "severity": severity, "message": message}
    if shot is not None:
        f["shot"] = shot
    return f


def _shot_reward_times(shot: dict) -> list[float]:
    times = shot.get("micro_reward_times")
    if isinstance(times, list) and times:
        return [float(t) for t in times]
    if shot.get("micro_reward"):
        return [float(shot.get("start", 0.0)) + 1.0]
    return []


def narrative_check(board: dict) -> dict:
    """Run N1-N5 over a storyboard dict. Never raises on old boards:
    a missing narrative block returns a no_narrative verdict with
    guidance instead of a crash."""
    shots = board.get("shots") or []
    narrative = board.get("narrative")
    if not isinstance(narrative, dict) or not narrative:
        return {
            "verdict": "no_narrative", "score": None, "blocked": False,
            "dimensions": {},
            "findings": [_finding(
                "N0", "error",
                "board has no narrative block — it predates v1.7 or was "
                "hand-built without one; regenerate with make_storyboard "
                "(v1.7+) or add the narrative fields, then re-run "
                "narrative-check")],
            "metrics": {}, "retell": "",
        }
    if shots and not any(s.get("beat_role") for s in shots):
        return {
            "verdict": "no_narrative", "score": None, "blocked": False,
            "dimensions": {},
            "findings": [_finding(
                "N0", "error",
                "shots carry no beat_role fields — the narrative layer "
                "is missing at shot level; regenerate with "
                "make_storyboard (v1.7+) or fill beat_role / value / "
                "causal_link per shot, then re-run narrative-check")],
            "metrics": {}, "retell": retell_sentence(narrative),
        }

    shape = narrative.get("shape", "spine")
    segment = narrative.get("segment", "full")
    total = float(board.get("total_seconds")
                  or (shots[-1].get("end") if shots else 0) or 0)
    prev_seconds = float(narrative.get("prev_seconds") or 0.0)
    film_total = prev_seconds + total if segment == "seg2" else total
    findings: list[dict] = []
    metrics: dict = {"shape": shape, "segment": segment,
                     "total_seconds": total}

    # --- N1: spine completeness -------------------------------------
    spine_fields = {
        "story_sentence": narrative.get("story_sentence", ""),
        "want": narrative.get("want", ""),
        "stakes": narrative.get("stakes", ""),
        "turn": narrative.get("turn", ""),
    }
    if shape == "kishotenketsu":
        spine_fields["reframe"] = narrative.get("reframe", "")
    else:
        spine_fields["obstacle"] = narrative.get("obstacle", "")
    for name, val in spine_fields.items():
        if not str(val).strip():
            findings.append(_finding(
                "N1", "error",
                f"spine field '{name}' is empty — the story spine has "
                f"a missing bone"))
    if not str(narrative.get("need", "")).strip():
        findings.append(_finding(
            "N1", "warning",
            "spine field 'need' is empty — the want has no underneath"))
    sentence = str(narrative.get("story_sentence", ""))
    if sentence_units(sentence) > 60:
        findings.append(_finding(
            "N1", "warning",
            f"story_sentence runs {sentence_units(sentence)} units "
            f"(>60: ~60 CJK chars / ~20 EN words) — a stranger must "
            f"retell it in one breath"))
    present = {k: str(v) for k, v in spine_fields.items() if str(v).strip()}
    if str(narrative.get("need", "")).strip():
        present["need"] = str(narrative["need"])
    keys = sorted(present)
    for a in range(len(keys)):
        for b in range(a + 1, len(keys)):
            sim = text_similarity(present[keys[a]], present[keys[b]])
            if sim >= 0.8:
                findings.append(_finding(
                    "N1", "error",
                    f"spine fields '{keys[a]}' and '{keys[b]}' are "
                    f"{sim:.2f} similar (>=0.8) — copy-pasted spine "
                    f"text is a fake spine"))

    # --- N2: single turn, position, flip -----------------------------
    turn_shots = [i for i, s in enumerate(shots)
                  if s.get("beat_role") == "turn"]
    if len(shots) == 1 and shots[0].get("value_before") != \
            shots[0].get("value_after"):
        turn_shots = [0]
    turn_pct = None
    if segment == "seg1":
        findings.append(_finding(
            "N2", "info",
            "turn deferred to segment 2 by design (seg1 ends with "
            "the Gap open)"))
    elif not turn_shots and segment == "seg2" and narrative.get("turn_done"):
        findings.append(_finding(
            "N2", "info",
            "turn landed in the previous segment; this segment "
            "plays the consequence"))
    elif not turn_shots:
        findings.append(_finding(
            "N2", "error",
            "no turn shot — nothing changes the value; the film is "
            "only pictures"))
    else:
        if len(turn_shots) > 1:
            findings.append(_finding(
                "N2", "error",
                f"{len(turn_shots)} turn shots "
                f"({[i + 1 for i in turn_shots]}) — a short film "
                f"carries exactly one turn"))
        ti = turn_shots[0]
        ts = shots[ti]
        # The turn lands early in its shot (the push-in stops dead ON
        # the turn), so position is measured at start + 25% of the
        # shot, not the midpoint. A single-shot film flips mid-shot
        # by design (single_reversal), so its turn sits at 50%.
        mid = float(ts.get("start", 0)) + float(ts.get("seconds", 0)) * (
            0.5 if len(shots) == 1 else 0.25)
        turn_pct = (prev_seconds + mid) / film_total if film_total else 0.0
        if not (0.40 <= turn_pct <= 0.75):
            findings.append(_finding(
                "N2", "error",
                f"turn shot {ti + 1} lands at {turn_pct:.0%} of the "
                f"film (window 40-75%) — too early reads as premise, "
                f"too late reads as an afterthought", shot=ti + 1))
        if ts.get("value_before") == ts.get("value_after"):
            findings.append(_finding(
                "N2", "error",
                f"turn shot {ti + 1} does not flip the value "
                f"({ts.get('value_name', 'value')} stays "
                f"{ts.get('value_before')}) — a turn without a value "
                f"reversal is only a new angle", shot=ti + 1))
    metrics["turn_position_pct"] = (round(turn_pct, 3)
                                    if turn_pct is not None else None)

    # --- N3: dead shots + mirror --------------------------------------
    dead = []
    for i, s in enumerate(shots):
        if s.get("value_before") == s.get("value_after") \
                and s.get("causal_link") == "and_then" \
                and s.get("beat_role") not in ("setup", "final_image"):
            dead.append(i + 1)
    if len(dead) >= 2:
        findings.append(_finding(
            "N3", "error",
            f"{len(dead)} dead shots {dead} — value unchanged, "
            f"and_then link, no setup/final job: pictures without "
            f"change"))
    elif len(dead) == 1:
        findings.append(_finding(
            "N3", "warning",
            f"shot {dead[0]} is dead — value unchanged and only an "
            f"and_then link; give it a flip, a causal link, or cut it",
            shot=dead[0]))
    metrics["dead_shots"] = dead
    opening = str(narrative.get("opening_image", ""))
    final = str(narrative.get("final_image", ""))
    shared = _tokens(opening) & _tokens(final)
    first_before = (narrative.get("value_start")
                    or (shots[0].get("value_before") if shots else None))
    last_after = shots[-1].get("value_after") if shots else None
    mirror_flip = bool(shots) and first_before != last_after
    mirror_ok = bool(shared) and mirror_flip
    metrics["mirror_ok"] = mirror_ok
    metrics["mirror_shared_tokens"] = sorted(shared)[:6]
    if segment == "seg1":
        findings.append(_finding(
            "N3", "info",
            "final-image mirror deferred to segment 2 (seg1 ends "
            "mid-Gap by design)"))
    elif not mirror_ok:
        why = []
        if not shared:
            why.append("opening/final images share no subject word")
        if not mirror_flip:
            why.append(f"value does not flip across the film "
                       f"({first_before} -> {last_after})")
        findings.append(_finding(
            "N3", "error",
            "opening/final mirror fails: " + "; ".join(why) +
            " — the last frame must re-read the first with new meaning"))

    # --- N4: hook gate --------------------------------------------------
    hook = narrative.get("hook") or {}
    first = shots[0] if shots else {}
    if first.get("beat_role") != "hook" and not hook.get("first_frame_mid_action"):
        findings.append(_finding(
            "N4", "error",
            "first shot is not a hook and does not open mid-action — "
            "the first second carries no promise", shot=1))
    open_loop = str(hook.get("open_loop", "")).strip()
    close_beat = hook.get("close_beat")
    closed = any(s.get("payoff_ref") for s in shots)
    if not open_loop:
        findings.append(_finding(
            "N4", "error",
            "hook opens no loop — no question for the viewer to "
            "stay for"))
    elif segment == "seg1":
        findings.append(_finding(
            "N4", "info",
            "open loop closes in segment 2 by design (seg1 ends "
            "with the Gap open)"))
    elif not closed:
        findings.append(_finding(
            "N4", "error",
            f"open loop '{open_loop}' is never closed — no shot "
            f"carries a payoff_ref"))
    elif close_beat and shots:
        ci = int(close_beat) - 1
        if 0 <= ci < len(shots) and not shots[ci].get("payoff_ref"):
            findings.append(_finding(
                "N4", "warning",
                f"hook.close_beat names shot {close_beat} but that "
                f"shot carries no payoff_ref", shot=int(close_beat)))
    reward_times: list[float] = []
    for s in shots:
        reward_times += _shot_reward_times(s)
    reward_times.sort()
    first_reward = reward_times[0] if reward_times else None
    metrics["first_reward_s"] = first_reward
    if first_reward is None:
        findings.append(_finding(
            "N4", "error",
            "no micro_reward anywhere — the viewer is never paid "
            "for staying"))
    elif first_reward > 3.0:
        findings.append(_finding(
            "N4", "error",
            f"first micro_reward lands at {first_reward:.1f}s "
            f"(>3s) — the hook window closes unpaid"))

    # --- N5: causality & payoff discipline -----------------------------
    links = [s.get("causal_link") for s in shots[1:]]
    causal = sum(1 for c in links if c in ("therefore", "but"))
    ratio = causal / len(links) if links else 1.0
    metrics["causal_ratio"] = round(ratio, 3)
    if links and ratio < 0.6:
        findings.append(_finding(
            "N5", "error",
            f"causal binding {ratio:.0%} (therefore+but) < 60% — "
            f"shots follow each other, they do not cause each other"))
    setups = {s.get("setup_ref") for s in shots if s.get("setup_ref")}
    setups |= set(narrative.get("setups") or [])
    payoffs = {s.get("payoff_ref") for s in shots if s.get("payoff_ref")}
    for ref in sorted(setups - payoffs):
        if segment == "seg1":
            continue
        findings.append(_finding(
            "N5", "warning",
            f"setup '{ref}' is never paid off — an orphan plant"))
    for ref in sorted(payoffs - setups):
        findings.append(_finding(
            "N5", "error",
            f"payoff '{ref}' has no setup — an unearned rescue; "
            f"coincidence may start trouble, never end it"))
    if shape != "kishotenketsu" and segment != "seg2":
        intro = [float(s.get("start", 0)) for s in shots
                 if s.get("obstacle_intro") or s.get("beat_role") == "obstacle"]
        first_obstacle = min(intro) if intro else None
        metrics["obstacle_first_pct"] = (
            round(first_obstacle / total, 3)
            if first_obstacle is not None and total else None)
        if first_obstacle is None:
            findings.append(_finding(
                "N5", "warning",
                "obstacle never appears on screen (no obstacle_intro "
                "or obstacle-role shot)"))
        elif total and first_obstacle / total > 0.25:
            findings.append(_finding(
                "N5", "warning",
                f"obstacle first appears at "
                f"{first_obstacle / total:.0%} (>25%) — the want "
                f"spends a quarter of the film unopposed"))
    gaps = [round(b - a, 2) for a, b in zip(reward_times, reward_times[1:])]
    metrics["max_reward_gap_s"] = max(gaps) if gaps else None
    if gaps and max(gaps) > 6.0:
        findings.append(_finding(
            "N5", "warning",
            f"micro_reward gap of {max(gaps):.1f}s (>6s) — a "
            f"stretch where the viewer is never paid"))

    # --- score -----------------------------------------------------------
    dims = {"spine": "N1", "turn": "N2", "hook": "N4", "causality": "N5"}
    dim_scores: dict[str, int] = {}
    for dim, rule in dims.items():
        errs = sum(1 for f in findings
                   if f["severity"] == "error"
                   and (f["rule"] == rule
                        or (dim == "turn" and f["rule"] == "N3"
                            and "mirror" in f["message"])
                        or (dim == "causality" and f["rule"] == "N3"
                            and "mirror" not in f["message"])))
        warns = sum(1 for f in findings
                    if f["severity"] == "warning"
                    and (f["rule"] == rule
                         or (dim == "turn" and f["rule"] == "N3"
                             and "mirror" in f["message"])
                         or (dim == "causality" and f["rule"] == "N3"
                             and "mirror" not in f["message"])))
        dim_scores[dim] = max(0, 25 - 12 * errs - 5 * warns)
    score = sum(dim_scores.values())
    blocked = any(f["severity"] == "error" for f in findings)
    verdict = "blocked" if blocked else (
        "warnings" if any(f["severity"] == "warning" for f in findings)
        else "pass")
    fixes = [f["message"] for f in findings
             if f["severity"] in ("error", "warning")][:3]
    return {
        "verdict": verdict, "score": score, "blocked": blocked,
        "dimensions": dim_scores, "findings": findings,
        "metrics": metrics, "top_fixes": fixes,
        "retell": retell_sentence(narrative),
        "story_sentence": narrative.get("story_sentence", ""),
        "shape": shape,
    }


def format_narrative_report(report: dict) -> str:
    lines = ["# Narrative check (N1-N5)", ""]
    if report["verdict"] == "no_narrative":
        lines.append("Verdict: **no narrative layer**")
        lines.append("")
        for f in report["findings"]:
            lines.append(f"- [{f['rule']}] {f['message']}")
        return "\n".join(lines) + "\n"
    lines.append(f"Story: {report.get('story_sentence', '')}")
    lines.append(f"Shape: {report.get('shape', '')} | "
                 f"Score: **{report['score']}/100** | "
                 f"Verdict: **{report['verdict']}**"
                 + (" — BLOCKED: fix the errors before generating"
                    if report["blocked"] else ""))
    dims = report.get("dimensions", {})
    lines.append("Dimensions: " + ", ".join(
        f"{k} {v}/25" for k, v in dims.items()))
    lines.append("")
    if report["findings"]:
        lines.append("## Findings")
        for f in report["findings"]:
            shot = f" (shot {f['shot']})" if f.get("shot") else ""
            lines.append(f"- [{f['rule']} · {f['severity']}]"
                         f"{shot} {f['message']}")
        lines.append("")
    else:
        lines.append("No findings — the spine holds.")
        lines.append("")
    m = report.get("metrics", {})
    lines.append("## Metrics")
    for k in ("turn_position_pct", "causal_ratio", "dead_shots",
              "mirror_ok", "first_reward_s", "max_reward_gap_s",
              "obstacle_first_pct"):
        if k in m:
            lines.append(f"- {k}: {m[k]}")
    lines.append("")
    lines.append("## Stranger retell (compare against the finished film)")
    lines.append(report.get("retell", ""))
    return "\n".join(lines) + "\n"


def narrative_prompt_line(shot: dict) -> str:
    """One compact line carrying the shot's narrative job into the
    generation prompt, so the model shoots the story beat, not just
    the picture. Empty for boards without the layer."""
    role = shot.get("beat_role")
    if not role:
        return ""
    causal = {
        "therefore": "therefore this beat follows from the last",
        "but": "but the obstacle pushes back here",
        "and_then": "and then the scene continues",
    }.get(shot.get("causal_link", ""), "")
    flip = ""
    if shot.get("value_before") != shot.get("value_after"):
        flip = (f" — the value flips here "
                f"({shot.get('value_name', 'value')} "
                f"{shot.get('value_before')}->{shot.get('value_after')})")
    reward = shot.get("micro_reward", "")
    reward_txt = f"; small reward: {reward}" if reward else ""
    return (f"Narrative beat: {role}; {causal}{flip}{reward_txt}. "
            f"Value held: {shot.get('value_name', 'change')} "
            f"{shot.get('value_before')}->{shot.get('value_after')}.")
