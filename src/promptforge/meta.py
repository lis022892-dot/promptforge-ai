"""Stage traceability stamps (``_meta``) — who made this, which review
round it survived, and whether a director approved it.

Method note (v1.9): attaching a small provenance block to every
production artifact — the stage that produced it, the director
review round it is on, the source that wrote it, and an explicit
approval bit — follows the per-section ``_meta`` discipline of
LuoJiangYong/muse-video-skill (MIT; structure studied, code written
from scratch here, standard library only). PromptForge stamps the
top level of dict artifacts (storyboards, manifests, ledgers,
checkpoint segment records) so any later tool can answer "which
round is this, and did a director sign it?" without guessing.

The review discipline is mechanical: a director gets at most
``MAX_REVIEW_ROUNDS`` (2) revise/reject rounds. A reject that lands
on — or arrives at — round 2 blocks the artifact
(``director_approved`` forced False, ``blocked`` True) instead of
looping forever; trying to spend a third round raises ValueError,
because round 3 is a process failure, not a review outcome.
Approvals (``approve`` / ``approve_conditions``) set
``director_approved`` and do not consume a round.
"""
from __future__ import annotations

from datetime import datetime, timezone

from . import __version__

MAX_REVIEW_ROUNDS = 2

VERDICTS = ("approve", "approve_conditions", "revise", "reject")
_APPROVING = ("approve", "approve_conditions")
_ROUND_CONSUMING = ("revise", "reject")

META_FIELDS = ("stage", "review_round", "source", "director_approved",
               "promptforge_version", "created_at")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(moment: datetime | str | None) -> str:
    """UTC ISO-8601 string; ``now`` may be a datetime or a ready string
    (tests pass a fixed value for determinism)."""
    if moment is None:
        return _utc_now().isoformat()
    if isinstance(moment, str):
        if not moment.strip():
            raise ValueError("now must be a non-empty ISO string")
        return moment
    if isinstance(moment, datetime):
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        return moment.astimezone(timezone.utc).isoformat()
    raise TypeError(f"now must be a datetime, an ISO string or None, "
                    f"got {type(moment).__name__}")


def _check_round(review_round: object) -> int:
    if isinstance(review_round, bool) or not isinstance(review_round, int):
        raise ValueError(f"review_round must be an integer, "
                         f"got {review_round!r}")
    if review_round < 0 or review_round > MAX_REVIEW_ROUNDS:
        raise ValueError(
            f"review_round must be 0-{MAX_REVIEW_ROUNDS}, "
            f"got {review_round} — a third director round is a process "
            f"failure, not a review outcome")
    return review_round


def stamp(obj: dict, *, stage: str, review_round: int = 0, source: str,
          director_approved: bool = False,
          now: datetime | str | None = None) -> dict:
    """Write the ``_meta`` traceability block onto ``obj`` (in place)
    and return ``obj`` for chaining.

    ``stage`` names the producing stage (e.g. ``"storyboard"``),
    ``source`` names who/what wrote the artifact (e.g.
    ``"make_storyboard"`` or a human handle). ``created_at`` is a UTC
    ISO string; pass ``now`` to pin it (tests, reproducible runs).
    """
    if not isinstance(obj, dict):
        raise TypeError(f"stamp target must be a dict, "
                        f"got {type(obj).__name__}")
    if not isinstance(stage, str) or not stage.strip():
        raise ValueError("stage must be a non-empty string")
    if not isinstance(source, str) or not source.strip():
        raise ValueError("source must be a non-empty string")
    obj["_meta"] = {
        "stage": stage,
        "review_round": _check_round(review_round),
        "source": source,
        "director_approved": bool(director_approved),
        "promptforge_version": __version__,
        "created_at": _iso(now),
    }
    return obj


def read_meta(obj: object) -> dict | None:
    """Return a copy of ``obj``'s ``_meta`` block, or None when the
    object carries none (pre-v1.9 artifacts stay readable)."""
    if not isinstance(obj, dict):
        return None
    meta = obj.get("_meta")
    if not isinstance(meta, dict):
        return None
    return dict(meta)


def bump_review(obj: dict, verdict: str) -> dict:
    """Record one director verdict on a stamped artifact.

    ``revise`` / ``reject`` consume one review round (+1).
    ``approve`` / ``approve_conditions`` set ``director_approved``
    and consume no round. A reject that lands on round
    ``MAX_REVIEW_ROUNDS`` — or arrives when the artifact is already
    there — blocks it: ``director_approved`` is forced False and the
    returned meta carries ``blocked: True``. Spending a round beyond
    the cap (a ``revise`` at round 2) raises ValueError.

    Returns the updated meta dict (including the ``blocked`` flag);
    the same flag is persisted inside ``_meta``.
    """
    meta = read_meta(obj)
    if meta is None:
        raise ValueError("cannot review an unstamped artifact — "
                         "call stamp() first so the round is traceable")
    verdict = str(verdict).strip().lower()
    if verdict not in VERDICTS:
        raise ValueError(f"verdict must be one of {VERDICTS}, "
                         f"got {verdict!r}")
    current = _check_round(meta.get("review_round", 0))
    blocked = False
    if verdict in _APPROVING:
        meta["director_approved"] = True
    elif verdict == "reject" and current >= MAX_REVIEW_ROUNDS:
        # Already spent both rounds: this reject is the forced
        # decision, and the decision is "blocked", not round 3.
        blocked = True
        meta["director_approved"] = False
    else:
        if current >= MAX_REVIEW_ROUNDS:
            raise ValueError(
                f"review_round is already {MAX_REVIEW_ROUNDS} — a "
                f"{verdict!r} verdict would spend round "
                f"{MAX_REVIEW_ROUNDS + 1}; the director must approve "
                f"or reject (reject blocks the artifact)")
        current += 1
        meta["review_round"] = current
        meta["director_approved"] = False
        if verdict == "reject" and current >= MAX_REVIEW_ROUNDS:
            blocked = True
    meta["blocked"] = blocked
    obj["_meta"] = meta
    return dict(meta)
