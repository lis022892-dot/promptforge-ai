"""Segment checkpoints — resume a production without redoing finished work.

Method note (v1.8): persisting per-stage state so a pipeline resumes
from the first unfinished stage follows the checkpoint method of
OpenMontage (AGPL-3.0; method studied, no code copied). PromptForge
goes one level finer — per *segment*, not per stage — because the
pain our users name is "one shot failed, the whole film restarted"
and "change one frame, redo everything". A segment is done only
when its artifact exists and its SHA-256 still matches the
checkpoint; anything else re-runs, and only that segment re-runs.

The retry rule is the Forge rule made executable: only the failed
segment is retried, at most ``max_attempts`` times (default 3, the
same cap as candidate-selection reshoots). Exhausted segments are
reported as blocked, never silently looped.

The state file is plain JSON, written atomically (temp file +
replace) so a crash mid-write cannot corrupt the resume record.
The Forge timeline station reads/writes the same format for its
render segments (see timeline_station/checkpoint.py in the skill).
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from .meta import MAX_REVIEW_ROUNDS, VERDICTS

STATUSES = ("pending", "in_progress", "done", "failed", "blocked")
DEFAULT_MAX_ATTEMPTS = 3


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class CheckpointState:
    """Segment-level production state for one project."""

    def __init__(self, project: str = "", max_attempts: int = DEFAULT_MAX_ATTEMPTS,
                 path: str | Path | None = None) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        self.project = project
        self.max_attempts = int(max_attempts)
        self.path = Path(path) if path else None
        self.segments: list[dict] = []
        if self.path and self.path.exists():
            self._load()

    # ---- construction ----

    def init_segments(self, segment_ids: list[str]) -> None:
        """Declare the segment list; existing segment records survive."""
        existing = {s["id"]: s for s in self.segments}
        self.segments = [existing.get(sid) or self._blank(sid)
                         for sid in segment_ids]
        self._save()

    @staticmethod
    def _blank(segment_id: str) -> dict:
        return {"id": segment_id, "status": "pending", "attempts": 0,
                "artifact": "", "sha256": "", "error": "",
                "review_round": 0, "review_verdict": "",
                "updated_at": _now()}

    @staticmethod
    def _backfill(seg: dict) -> dict:
        """Old state files predate the review fields; default them
        (review_round 0) so a v1.8 checkpoint resumes under v1.9."""
        seg.setdefault("review_round", 0)
        seg.setdefault("review_verdict", "")
        return seg

    # ---- transitions ----

    def start(self, segment_id: str) -> dict:
        seg = self._find(segment_id)
        if seg["status"] == "blocked":
            raise ValueError(
                f"segment {segment_id!r} is blocked by director "
                f"review (round {seg.get('review_round', 0)}); "
                f"approve it via review() or reset() it after "
                f"fixing the brief")
        if seg["attempts"] >= self.max_attempts and seg["status"] != "done":
            raise ValueError(
                f"segment {segment_id!r} exhausted its {self.max_attempts} "
                f"attempts; fix the cause or raise max_attempts explicitly")
        seg["status"] = "in_progress"
        seg["attempts"] += 1
        seg["error"] = ""
        seg["updated_at"] = _now()
        self._save()
        return dict(seg)

    def mark_done(self, segment_id: str, artifact: str | Path) -> dict:
        seg = self._find(segment_id)
        artifact_path = Path(artifact)
        if not artifact_path.exists():
            raise ValueError(
                f"cannot mark {segment_id!r} done: artifact "
                f"{artifact} does not exist")
        seg["status"] = "done"
        seg["artifact"] = str(artifact_path)
        seg["sha256"] = sha256_file(artifact_path)
        seg["error"] = ""
        seg["updated_at"] = _now()
        self._save()
        return dict(seg)

    def mark_failed(self, segment_id: str, error: str = "") -> dict:
        seg = self._find(segment_id)
        seg["status"] = "failed"
        seg["error"] = error
        seg["updated_at"] = _now()
        self._save()
        return dict(seg)

    def reset(self, segment_id: str) -> dict:
        """Send a segment back to pending (e.g. after a prompt fix).
        The review slate is wiped too: a reset segment starts a
        fresh director review at round 0."""
        seg = self._find(segment_id)
        seg["status"] = "pending"
        seg["artifact"] = ""
        seg["sha256"] = ""
        seg["error"] = ""
        seg["review_round"] = 0
        seg["review_verdict"] = ""
        seg["updated_at"] = _now()
        self._save()
        return dict(seg)

    def review(self, segment_id: str, verdict: str) -> dict:
        """Record one director verdict on a segment (v1.9).

        ``approve`` / ``approve_conditions`` mark the segment done
        (an approval also unblocks a review-blocked segment — at
        round 2 the director must decide, and approve is a valid
        decision). ``revise`` / ``reject`` consume one review round
        and send the segment back to pending for rework. A reject
        that lands on round ``MAX_REVIEW_ROUNDS`` (2), or arrives
        when both rounds are already spent, blocks the segment
        instead of looping; a ``revise`` beyond the cap raises
        ValueError. Generation ``attempts`` are untouched — review
        rounds and generation attempts are separate budgets.
        """
        seg = self._find(segment_id)
        verdict = str(verdict).strip().lower()
        if verdict not in VERDICTS:
            raise ValueError(f"verdict must be one of {VERDICTS}, "
                             f"got {verdict!r}")
        current = int(seg.get("review_round", 0))
        if current < 0 or current > MAX_REVIEW_ROUNDS:
            raise ValueError(
                f"segment {segment_id!r} carries review_round "
                f"{current}, outside 0-{MAX_REVIEW_ROUNDS} — the "
                f"state file is corrupt")
        seg["review_verdict"] = verdict
        if verdict in ("approve", "approve_conditions"):
            seg["status"] = "done"
            seg["error"] = ""
        elif verdict == "reject" and current >= MAX_REVIEW_ROUNDS:
            seg["status"] = "blocked"
            seg["error"] = (f"director rejected at review round "
                            f"{current} (cap {MAX_REVIEW_ROUNDS})")
        elif current >= MAX_REVIEW_ROUNDS:
            raise ValueError(
                f"segment {segment_id!r} already spent its "
                f"{MAX_REVIEW_ROUNDS} review rounds — the director "
                f"must approve or reject (reject blocks the segment)")
        else:
            current += 1
            seg["review_round"] = current
            if verdict == "reject" and current >= MAX_REVIEW_ROUNDS:
                seg["status"] = "blocked"
                seg["error"] = (f"director rejected at review round "
                                f"{current} (cap {MAX_REVIEW_ROUNDS})")
            else:
                seg["status"] = "pending"
                seg["error"] = ""
        seg["updated_at"] = _now()
        self._save()
        return dict(seg)

    # ---- resume logic ----

    def segment_state(self, segment_id: str) -> str:
        """Effective state: done only if the artifact still verifies."""
        seg = self._find(segment_id)
        if seg["status"] != "done":
            return seg["status"]
        artifact = Path(seg["artifact"])
        if not artifact.exists():
            return "missing"
        if seg["sha256"] and sha256_file(artifact) != seg["sha256"]:
            return "stale"
        return "done"

    def resume_plan(self) -> dict:
        """What to run next: unfinished segments, in order.

        Done-and-verified segments are skipped. Missing/stale
        artifacts re-run. Segments that exhausted their attempts are
        listed as blocked with their last error — resuming never
        silently loops a hopeless segment.
        """
        todo, blocked, done = [], [], []
        for seg in self.segments:
            state = self.segment_state(seg["id"])
            if state == "done":
                done.append(seg["id"])
            elif state == "blocked" or (
                    seg["attempts"] >= self.max_attempts
                    and state != "in_progress"):
                # Two ways to be blocked, one list: generation
                # attempts exhausted, or the director rejected the
                # segment at the review-round cap. Either way,
                # resuming must not silently re-run it.
                blocked.append({"id": seg["id"], "state": state,
                                "attempts": seg["attempts"],
                                "review_round": seg.get("review_round", 0),
                                "error": seg["error"]})
            else:
                todo.append({"id": seg["id"], "state": state,
                             "attempts": seg["attempts"],
                             "attempts_left": self.max_attempts - seg["attempts"]})
        return {"project": self.project, "todo": todo,
                "blocked": blocked, "done": done,
                "complete": not todo and not blocked,
                "next": todo[0]["id"] if todo else None}

    def status(self) -> dict:
        rows = []
        for seg in self.segments:
            rows.append({**seg, "effective_state": self.segment_state(seg["id"])})
        return {"project": self.project, "max_attempts": self.max_attempts,
                "segments": rows,
                "done": sum(1 for r in rows if r["effective_state"] == "done"),
                "total": len(rows)}

    def format_status(self) -> str:
        plan = self.resume_plan()
        lines = [f"checkpoints: {len(plan['done'])}/{len(self.segments)} "
                 f"segments done (max {self.max_attempts} attempts each)"]
        for seg in self.segments:
            state = self.segment_state(seg["id"])
            review = (f"  review round {seg.get('review_round', 0)}"
                      f"/{MAX_REVIEW_ROUNDS}"
                      if seg.get("review_round") else "")
            lines.append(f"  {seg['id']:<24} {state:<12} "
                         f"attempts {seg['attempts']}{review}"
                         + (f"  error: {seg['error']}" if seg["error"] else ""))
        if plan["next"]:
            lines.append(f"next to run: {plan['next']}")
        for b in plan["blocked"]:
            if b["state"] == "blocked":
                lines.append(
                    f"BLOCKED: {b['id']} director review blocked at "
                    f"round {b.get('review_round', 0)} "
                    f"({b['error'] or 'rejected at the round cap'})")
            else:
                lines.append(f"BLOCKED: {b['id']} exhausted {b['attempts']} "
                             f"attempts ({b['error'] or 'no error recorded'})")
        if plan["complete"]:
            lines.append("all segments done and verified")
        return "\n".join(lines)

    # ---- persistence ----

    def _save(self) -> None:
        if self.path is None:
            return
        data = {"version": "1.0", "project": self.project,
                "max_attempts": self.max_attempts,
                "segments": self.segments}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
        tmp.replace(self.path)

    def _load(self) -> None:
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.project = data.get("project", self.project)
        self.max_attempts = int(data.get("max_attempts", self.max_attempts))
        self.segments = [self._backfill(seg)
                         for seg in data.get("segments", [])
                         if isinstance(seg, dict)]

    def _find(self, segment_id: str) -> dict:
        for seg in self.segments:
            if seg["id"] == segment_id:
                return seg
        raise KeyError(f"segment {segment_id!r} not in checkpoint state; "
                       f"known: {[s['id'] for s in self.segments]}")


def segments_from_board(board: dict) -> list[str]:
    """Segment ids for a storyboard: one per shot, shot-<index>."""
    return [f"shot-{shot.get('index', i + 1)}"
            for i, shot in enumerate(board.get("shots", []))]
