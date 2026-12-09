"""Budget guard — estimate, reserve, reconcile, and keep the ledger.

Method note (v1.8): the four-step budget discipline (preflight
estimate -> reserve before execution -> reconcile actuals -> refund
on cancel), the three gates (single-action approval threshold,
first-paid-use approval, total cap minus a reserve holdback) and the
observe/warn/cap modes follow the budget-governance method of
OpenMontage (AGPL-3.0; method studied, no code copied). The state
machine, estimation inputs (our storyboard JSON) and every line of
code here are PromptForge's own.

Why this exists: generation backends bill per clip/second, and the
real cost of a film is attempts x unit price, not the sticker price
of one successful take. The guard makes that visible *before* money
moves: ``estimate_plan`` itemizes a production plan with a retry
buffer and a low-high range, ``BudgetGuard.reserve`` refuses (cap
mode) or flags (warn mode) anything over the approval threshold or
the usable budget, and the JSON ledger is the project's cost record
— paste ``budget summary`` into the publish package so every film
ships with its cost line attached.

Local and deterministic: no network, no API key, no telemetry. The
guard never calls a backend; it only accounts for planned spend.
"""
from __future__ import annotations

import json
import math
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .backends import estimate_cost, get_backend

MODES = ("observe", "warn", "cap")

# Rejected takes are normal in AI video; a plan that budgets exactly
# one attempt per shot is a plan to overspend. 1.3x is the planning
# buffer (the low end of the range assumes first-try success).
RETRY_BUFFER = 1.3
HIGH_UPLIFT = 1.15

DEFAULTS = {
    "total_usd": 10.0,
    "single_action_approval_usd": 0.50,
    "reserve_pct": 0.10,
    "mode": "cap",
    "require_approval_for_new_paid_backend": True,
}


class BudgetExceededError(Exception):
    """Raised when a reservation would exceed the usable budget (cap mode)."""


class ApprovalRequiredError(Exception):
    """Raised when a reservation needs human approval first."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id() -> str:
    return uuid.uuid4().hex[:12]


class BudgetGuard:
    """Tracks estimated, reserved and actual spend for one project."""

    def __init__(self, total_usd: float = DEFAULTS["total_usd"],
                 single_action_approval_usd: float = DEFAULTS["single_action_approval_usd"],
                 reserve_pct: float = DEFAULTS["reserve_pct"],
                 mode: str = DEFAULTS["mode"],
                 require_approval_for_new_paid_backend: bool = True,
                 ledger_path: str | Path | None = None,
                 price_overrides: dict | None = None) -> None:
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        if total_usd < 0 or single_action_approval_usd < 0:
            raise ValueError("budget amounts must be >= 0")
        if not 0.0 <= reserve_pct < 1.0:
            raise ValueError("reserve_pct must be in [0, 1)")
        self.total_usd = float(total_usd)
        self.single_action_approval_usd = float(single_action_approval_usd)
        self.reserve_pct = float(reserve_pct)
        self.mode = mode
        self.require_approval_for_new_paid_backend = require_approval_for_new_paid_backend
        self.ledger_path = Path(ledger_path) if ledger_path else None
        self.price_overrides = dict(price_overrides or {})
        self.entries: list[dict] = []
        self._approved_backends: set[str] = set()
        if self.ledger_path and self.ledger_path.exists():
            self._load()

    # ---- derived amounts ----

    @property
    def spent_usd(self) -> float:
        return sum(e.get("actual_usd", 0.0) for e in self.entries
                   if e["status"] in ("completed", "failed"))

    @property
    def reserved_usd(self) -> float:
        return sum(e.get("reserved_usd", 0.0) for e in self.entries
                   if e["status"] == "reserved")

    @property
    def remaining_usd(self) -> float:
        return self.total_usd - self.spent_usd - self.reserved_usd

    @property
    def usable_usd(self) -> float:
        """Remaining budget minus the reserve holdback."""
        return max(0.0, self.remaining_usd - self.total_usd * self.reserve_pct)

    def snapshot(self) -> dict:
        return {
            "mode": self.mode,
            "budget_total_usd": round(self.total_usd, 4),
            "spent_usd": round(self.spent_usd, 4),
            "reserved_usd": round(self.reserved_usd, 4),
            "remaining_usd": round(self.remaining_usd, 4),
            "usable_usd": round(self.usable_usd, 4),
            "single_action_approval_usd": self.single_action_approval_usd,
            "approved_backends": sorted(self._approved_backends),
            "entries": len(self.entries),
        }

    # ---- state machine ----

    def estimate(self, backend: str, operation: str, *,
                 seconds: float = 0.0, count: float = 0.0,
                 estimated_usd: float | None = None) -> str:
        """Record a preflight estimate; returns the entry id.

        With ``estimated_usd`` omitted the amount comes from the
        backend registry (seconds/count -> units x price).
        """
        get_backend(backend)  # fail early on a typo'd backend name
        if estimated_usd is None:
            est = estimate_cost(backend, seconds=seconds, count=count,
                                overrides=self.price_overrides)
            estimated_usd = est["total_usd"]
            basis = (f"{est['units']:g} {est['cost_unit']} x "
                     f"${est['unit_price_usd']:g} ({est['price_basis']})")
        else:
            basis = "caller-supplied estimate"
        entry_id = _new_id()
        self.entries.append({
            "id": entry_id, "backend": backend, "operation": operation,
            "status": "estimated",
            "estimated_usd": round(float(estimated_usd), 4),
            "reserved_usd": 0.0, "actual_usd": 0.0,
            "basis": basis, "timestamp": _now(),
        })
        self._save()
        return entry_id

    def check(self, entry_id: str) -> dict:
        """Dry-run the gates for an estimated entry without reserving.

        Returns {"ok": bool, "reasons": [...]} — every gate that would
        block or flag the reservation, in plain language.
        """
        entry = self._find(entry_id)
        self._require(entry, "estimated", "check")
        amount = entry["estimated_usd"]
        reasons: list[str] = []
        blocked = False
        if amount > self.single_action_approval_usd:
            reasons.append(
                f"single action ${amount:.2f} exceeds the approval "
                f"threshold ${self.single_action_approval_usd:.2f}")
            blocked = blocked or self.mode != "observe"
        if (self.require_approval_for_new_paid_backend and amount > 0
                and entry["backend"] not in self._approved_backends):
            reasons.append(
                f"first paid use of backend {entry['backend']!r} "
                f"requires approval")
            blocked = blocked or self.mode != "observe"
        if amount > self.usable_usd:
            reasons.append(
                f"${amount:.2f} exceeds usable budget ${self.usable_usd:.2f} "
                f"(total ${self.total_usd:.2f}, spent ${self.spent_usd:.2f}, "
                f"reserved ${self.reserved_usd:.2f}, "
                f"holdback {self.reserve_pct:.0%})")
            blocked = blocked or self.mode == "cap"
        return {"ok": not blocked, "mode": self.mode, "reasons": reasons,
                "entry_id": entry_id, "estimated_usd": amount}

    def reserve(self, entry_id: str, *, approved: bool = False) -> dict:
        """Reserve budget for an estimated entry.

        ``approved=True`` records that a human approved this action
        (covers the threshold and first-paid-use gates, never the cap).
        Raises ApprovalRequiredError / BudgetExceededError with a
        readable reason; warn mode reserves but stamps the warning.
        """
        entry = self._find(entry_id)
        self._require(entry, "estimated", "reserve")
        amount = entry["estimated_usd"]
        if approved:
            self._approved_backends.add(entry["backend"])
        verdict = self.check(entry_id)
        approval_reasons = [r for r in verdict["reasons"]
                            if "exceeds usable budget" not in r]
        budget_reasons = [r for r in verdict["reasons"]
                          if "exceeds usable budget" in r]
        if approval_reasons and not approved and self.mode != "observe":
            raise ApprovalRequiredError(
                "approval required: " + "; ".join(approval_reasons)
                + ". Re-run with approval, or split the action.")
        if budget_reasons:
            if self.mode == "cap":
                raise BudgetExceededError(
                    "budget exceeded: " + "; ".join(budget_reasons)
                    + ". Raise the project total or cut scope.")
            if self.mode == "warn":
                entry["budget_warning"] = "; ".join(budget_reasons)
        entry["status"] = "reserved"
        entry["reserved_usd"] = amount
        entry["approved"] = bool(approved)
        entry["timestamp"] = _now()
        self._save()
        return dict(entry)

    def discard(self, entry_id: str) -> None:
        """Drop an estimated entry that was only a preflight probe."""
        entry = self._find(entry_id)
        self._require(entry, "estimated", "discard")
        self.entries.remove(entry)
        self._save()

    def approve_backend(self, backend: str) -> None:
        get_backend(backend)
        self._approved_backends.add(backend)
        self._save()

    def reconcile(self, entry_id: str, actual_usd: float,
                  success: bool = True) -> dict:
        """Close a reservation with the actual spend (success or failure)."""
        entry = self._find(entry_id)
        self._require(entry, "reserved", "reconcile")
        entry["status"] = "completed" if success else "failed"
        entry["actual_usd"] = round(float(actual_usd), 4)
        entry["reserved_usd"] = 0.0
        entry["timestamp"] = _now()
        self._save()
        return dict(entry)

    def refund(self, entry_id: str) -> dict:
        """Cancel a reservation that will not execute."""
        entry = self._find(entry_id)
        self._require(entry, "reserved", "refund")
        entry["status"] = "refunded"
        entry["reserved_usd"] = 0.0
        entry["timestamp"] = _now()
        self._save()
        return dict(entry)

    # ---- plan estimation ----

    def estimate_plan(self, items: list[dict]) -> dict:
        """Itemized estimate for a production plan.

        Each item: {"backend", "operation", "seconds"|"count",
        "attempts" (default: RETRY_BUFFER applied as fractional
        attempts)}. Returns line items, a buffered total, a low-high
        range (low = everything works first try), the sample cost of
        the first two items, and the guard verdict for the total.
        """
        lines = []
        for item in items:
            est = estimate_cost(item["backend"],
                                seconds=float(item.get("seconds", 0.0)),
                                count=float(item.get("count", 0.0)),
                                overrides=self.price_overrides)
            attempts = float(item.get("attempts", RETRY_BUFFER))
            total = round(est["total_usd"] * attempts, 4)
            lines.append({
                "backend": est["backend"],
                "operation": item.get("operation", ""),
                "units": est["units"],
                "cost_unit": est["cost_unit"],
                "unit_price_usd": est["unit_price_usd"],
                "attempts": attempts,
                "total_usd": total,
                "basis": (f"{est['units']:g} {est['cost_unit']} x "
                          f"${est['unit_price_usd']:g} x {attempts:g} attempts"),
            })
        subtotal = round(sum(l["total_usd"] for l in lines), 4)
        low = round(sum(l["total_usd"] / l["attempts"] for l in lines), 4)
        sample = round(sum(l["total_usd"] for l in lines[:2]), 4)
        verdict = self._plan_verdict(subtotal)
        return {
            "line_items": lines,
            "total_usd": subtotal,
            "total_range_usd": {"low": low,
                                "high": round(subtotal * HIGH_UPLIFT, 4)},
            "sample_cost_usd": sample,
            "retry_buffer": RETRY_BUFFER,
            "verdict": verdict,
            "assumptions": [
                "attempts default to a 1.3x retry buffer (rejected takes "
                "are normal); low end assumes first-try success",
                "prices are registry planning defaults unless the "
                "project overrides them",
            ],
        }

    def _plan_verdict(self, total: float) -> dict:
        reasons = []
        if total > self.usable_usd:
            reasons.append(
                f"plan total ${total:.2f} exceeds usable budget "
                f"${self.usable_usd:.2f}")
        if total > self.single_action_approval_usd:
            reasons.append(
                f"plan total ${total:.2f} exceeds the single-action "
                f"approval threshold ${self.single_action_approval_usd:.2f} "
                f"— reserve per shot/segment, not as one action")
        return {"ok": not reasons or self.mode == "observe",
                "mode": self.mode, "reasons": reasons}

    def estimate_from_board(self, board: dict, backend: str = "generic-video",
                            attempts: float = RETRY_BUFFER,
                            image_backend: str = "generic-image",
                            images_per_shot: float = 1.0) -> dict:
        """Estimate a storyboard's generation cost, shot by shot.

        Video cost comes from each shot's duration on ``backend``;
        stills (anchors/keyframes) from ``images_per_shot`` on
        ``image_backend``. Dialogue word count is priced on cloud TTS
        only when the board carries spoken lines.
        """
        items = []
        for shot in board.get("shots", []):
            seconds = float(shot.get("duration_seconds")
                            or shot.get("seconds") or 0.0)
            if seconds <= 0:
                continue
            items.append({
                "backend": backend,
                "operation": f"shot {shot.get('index', '?')} generation",
                "seconds": seconds, "attempts": attempts,
            })
            if images_per_shot > 0:
                items.append({
                    "backend": image_backend,
                    "operation": f"shot {shot.get('index', '?')} anchor still",
                    "count": images_per_shot, "attempts": attempts,
                })
        words = _board_dialogue_words(board)
        if words > 0:
            items.append({"backend": "cloud-tts",
                          "operation": "dialogue narration",
                          "count": words, "attempts": 1.0})
        plan = self.estimate_plan(items)
        plan["board_title"] = board.get("title", "")
        plan["shots"] = len(board.get("shots", []))
        plan["dialogue_words"] = words
        return plan

    # ---- reporting ----

    def summary(self) -> dict:
        by_backend: dict[str, dict] = {}
        for e in self.entries:
            row = by_backend.setdefault(e["backend"], {
                "entries": 0, "estimated_usd": 0.0, "actual_usd": 0.0})
            row["entries"] += 1
            row["estimated_usd"] = round(row["estimated_usd"]
                                         + e.get("estimated_usd", 0.0), 4)
            row["actual_usd"] = round(row["actual_usd"]
                                      + e.get("actual_usd", 0.0), 4)
        snap = self.snapshot()
        snap["by_backend"] = by_backend
        snap["cost_line"] = (
            f"production cost: ${self.spent_usd:.2f} actual / "
            f"${self.total_usd:.2f} budget "
            f"({len(self.entries)} ledger entries)")
        return snap

    def format_summary(self) -> str:
        s = self.summary()
        lines = [
            f"Budget guard ({s['mode']} mode): "
            f"${s['spent_usd']:.2f} spent, ${s['reserved_usd']:.2f} reserved, "
            f"${s['usable_usd']:.2f} usable of ${s['budget_total_usd']:.2f}",
        ]
        for name, row in sorted(s["by_backend"].items()):
            lines.append(f"  {name:<22} {row['entries']} entries  "
                         f"est ${row['estimated_usd']:.2f}  "
                         f"actual ${row['actual_usd']:.2f}")
        lines.append(s["cost_line"])
        return "\n".join(lines)

    # ---- persistence ----

    def _save(self) -> None:
        if self.ledger_path is None:
            return
        data = {
            "version": "1.0",
            "config": {
                "total_usd": self.total_usd,
                "single_action_approval_usd": self.single_action_approval_usd,
                "reserve_pct": self.reserve_pct,
                "mode": self.mode,
                "require_approval_for_new_paid_backend":
                    self.require_approval_for_new_paid_backend,
                "price_overrides": self.price_overrides,
            },
            "budget_spent_usd": round(self.spent_usd, 4),
            "budget_reserved_usd": round(self.reserved_usd, 4),
            "approved_backends": sorted(self._approved_backends),
            "entries": self.entries,
        }
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.ledger_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
        tmp.replace(self.ledger_path)

    def _load(self) -> None:
        data = json.loads(self.ledger_path.read_text(encoding="utf-8"))
        cfg = data.get("config", {})
        self.total_usd = float(cfg.get("total_usd", self.total_usd))
        self.single_action_approval_usd = float(
            cfg.get("single_action_approval_usd",
                    self.single_action_approval_usd))
        self.reserve_pct = float(cfg.get("reserve_pct", self.reserve_pct))
        self.mode = cfg.get("mode", self.mode)
        self.require_approval_for_new_paid_backend = bool(
            cfg.get("require_approval_for_new_paid_backend",
                    self.require_approval_for_new_paid_backend))
        self.price_overrides = dict(cfg.get("price_overrides",
                                            self.price_overrides))
        self.entries = data.get("entries", [])
        self._approved_backends = set(data.get("approved_backends", []))

    # ---- helpers ----

    def _find(self, entry_id: str) -> dict:
        for e in self.entries:
            if e["id"] == entry_id:
                return e
        raise KeyError(f"budget entry {entry_id!r} not found")

    @staticmethod
    def _require(entry: dict, status: str, operation: str) -> None:
        if entry["status"] != status:
            raise ValueError(
                f"cannot {operation} entry {entry['id']!r} with status "
                f"{entry['status']!r}; expected {status!r}")


def _board_dialogue_words(board: dict) -> int:
    words = 0
    for shot in board.get("shots", []):
        for key in ("dialogue", "voiceover", "voiceover_en", "narration"):
            value = shot.get(key)
            if isinstance(value, str):
                words += len(value.split())
            elif isinstance(value, dict):
                for line in value.get("lines", []) or []:
                    if isinstance(line, str):
                        words += len(line.split())
                    elif isinstance(line, dict):
                        words += len(str(line.get("text", "")).split())
    return words


def format_plan(plan: dict) -> str:
    lines = ["Cost estimate (planning prices, retry buffer included):"]
    for l in plan["line_items"]:
        lines.append(f"  {l['backend']:<22} {l['operation']:<38} "
                     f"${l['total_usd']:.2f}  ({l['basis']})")
    r = plan["total_range_usd"]
    lines.append(f"  total ${plan['total_usd']:.2f}  "
                 f"(range ${r['low']:.2f}–${r['high']:.2f}; "
                 f"first-two-items sample ${plan['sample_cost_usd']:.2f})")
    verdict = plan["verdict"]
    if verdict["reasons"]:
        mark = "OK (observe)" if verdict["ok"] else "BLOCKED"
        lines.append(f"  guard verdict: {mark}")
        for reason in verdict["reasons"]:
            lines.append(f"    - {reason}")
    else:
        lines.append("  guard verdict: OK")
    return "\n".join(lines)


def load_guard(path: str | Path | None = None, **overrides) -> BudgetGuard:
    """Open a guard on a ledger file (created on first write)."""
    return BudgetGuard(ledger_path=path, **overrides)


def guard_from_config_file(path: str | Path) -> BudgetGuard:
    """Build a guard from a project budget JSON config.

    Config shape: {"total_usd": 10, "single_action_approval_usd": 0.5,
    "reserve_pct": 0.1, "mode": "cap", "price_overrides": {...},
    "ledger": "cost-ledger.json"} — ledger resolves next to the config.
    """
    cfg_path = Path(path)
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    ledger = cfg.get("ledger")
    ledger_path = (cfg_path.parent / ledger) if ledger else None
    return BudgetGuard(
        total_usd=float(cfg.get("total_usd", DEFAULTS["total_usd"])),
        single_action_approval_usd=float(
            cfg.get("single_action_approval_usd",
                    DEFAULTS["single_action_approval_usd"])),
        reserve_pct=float(cfg.get("reserve_pct", DEFAULTS["reserve_pct"])),
        mode=cfg.get("mode", DEFAULTS["mode"]),
        require_approval_for_new_paid_backend=bool(
            cfg.get("require_approval_for_new_paid_backend", True)),
        ledger_path=ledger_path,
        price_overrides=cfg.get("price_overrides"),
    )
