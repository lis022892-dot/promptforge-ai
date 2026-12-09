"""Asset registry + license ledger — one inventory for a film's assets.

Method note (v1.8): requiring provenance (provider, license,
original URL) on every sourced asset and treating a missing license
as a hard failure follows the asset-manifest discipline of
OpenMontage's documentary pipeline (AGPL-3.0; method studied, no
code copied). The ledger format, the validator and the scaffold
here are PromptForge's own.

Method note (v1.9): the registry half — typed asset ids
(C01/S01/P01/PRD01/KF01/REF01), ``@ID`` mentions in shot text
resolving against the registry, an unregistered mention as a hard
error, canonical reference images outranking generated ones —
follows the file-registry discipline of LuoJiangYong's
muse-video-skill (MIT; structure studied, implementation our own,
standard library only).

The pain this answers: "free" stock and generated media still carry
terms, and the time to discover a missing license is before
publishing, not after a takedown. The ledger is a project-level
JSON inventory — source type, provider, license, original URL,
intended use, cost — and ``validate_assets`` refuses to call a
project publishable while an external asset lacks license evidence.
The registry is the storyboard-level list of named assets
(``board["assets"]``); ``scaffold_from_board`` joins the two: every
registered asset gets a ledger entry, and every shot entry links
back to the registry ids it references.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

SOURCE_TYPES = ("generated", "stock", "public_domain", "licensed", "user")

# ---------------------------------------------------------------------------
# Asset registry (v1.9). A registry is a plain list[dict] — the same
# shape ``board["assets"]`` already carries — so boards, JSON files
# and hand-built registries all speak one format. Every entry:
#   id         typed id, prefix from ID_PREFIX + two digits (C01)
#   type       one of ASSET_TYPES
#   label      human-readable name / description
#   reference  {"path": local path or "", "scope": what it anchors}
#   lock_text  identity wording pasted into prompts ("" = none)
#   first_shot first shot index referencing it, or None
#   shots      shot indices referencing it (registry-time record)
#   canonical  True when this entry is the authoritative version
# Keyframe entries may also carry "snapshot_id": the SNAP id the
# keyframe freezes, checked against the shots' snapshot chain.
# ---------------------------------------------------------------------------

ASSET_TYPES = ("character", "scene", "prop", "product", "keyframe",
               "reference")

ID_PREFIX = {"character": "C", "scene": "S", "prop": "P",
             "product": "PRD", "keyframe": "KF", "reference": "REF"}

_PREFIX_ORDER = {prefix: i for i, prefix in enumerate(
    ("C", "S", "P", "PRD", "KF", "REF"))}

# The mention syntax shot text uses: @C01, @PRD01, @KF02 ...
MENTION_RE = re.compile(r"@([A-Z]{1,3}\d{2})\b")

# Pre-v1.9 boards named the legacy trio bare (no @) in state chains
# and cut contracts; bare trio ids still count as mentions.
_LEGACY_BARE_RE = re.compile(r"\b(C01|S01|P01)\b")

_LEGACY_IDS = ("C01", "S01", "P01")


def make_asset_id(asset_type: str, n: int) -> str:
    """Typed asset id: make_asset_id("product", 2) -> "PRD02"."""
    if asset_type not in ID_PREFIX:
        raise ValueError(
            f"unknown asset type {asset_type!r}; expected one of {ASSET_TYPES}")
    if not isinstance(n, int) or not 1 <= n <= 99:
        raise ValueError(f"asset number must be an int in 1..99, got {n!r}")
    return f"{ID_PREFIX[asset_type]}{n:02d}"


def _normalize_reference(reference) -> dict:
    if reference is None:
        return {"path": "", "scope": ""}
    if isinstance(reference, str):
        return {"path": reference, "scope": ""}
    if isinstance(reference, dict):
        return {"path": str(reference.get("path", "") or ""),
                "scope": str(reference.get("scope", "") or "")}
    raise ValueError("reference must be a path string or a "
                     "{path, scope} dict")


def _next_number(registry: list[dict], asset_type: str) -> int:
    prefix = ID_PREFIX[asset_type]
    used = []
    for entry in registry:
        aid = str(entry.get("id", ""))
        if aid.startswith(prefix) and aid[len(prefix):].isdigit():
            used.append(int(aid[len(prefix):]))
    return max(used, default=0) + 1


def register_asset(registry: list[dict], asset_type: str, label: str,
                   **kw) -> dict:
    """Add an asset to ``registry`` (mutated in place) and return it.

    The id auto-numbers within its type (next free number) unless
    ``id=`` is passed. Keyword fields: ``reference`` (path string or
    {path, scope}), ``lock_text``, ``first_shot``, ``shots``,
    ``canonical`` and, for keyframes, ``snapshot_id``. A duplicate
    id or unknown type raises ValueError — a registry that silently
    reuses an id would make every ``@ID`` mention ambiguous.
    ``canonical`` defaults to True for a reference asset that
    carries a reference path (the user's own image outranks a
    generated stand-in), False otherwise."""
    if asset_type not in ASSET_TYPES:
        raise ValueError(
            f"unknown asset type {asset_type!r}; expected one of {ASSET_TYPES}")
    asset_id = kw.pop("id", None) or make_asset_id(
        asset_type, _next_number(registry, asset_type))
    if resolve_asset(registry, asset_id) is not None:
        raise ValueError(f"duplicate asset id {asset_id!r} — already "
                         "registered")
    reference = _normalize_reference(kw.pop("reference", None))
    canonical = kw.pop("canonical", None)
    if canonical is None:
        canonical = asset_type == "reference" and bool(reference["path"])
    entry = {
        "id": asset_id,
        "type": asset_type,
        "label": str(label),
        "reference": reference,
        "lock_text": str(kw.pop("lock_text", "") or ""),
        "first_shot": kw.pop("first_shot", None),
        "shots": list(kw.pop("shots", []) or []),
        "canonical": bool(canonical),
    }
    if "snapshot_id" in kw:
        entry["snapshot_id"] = kw.pop("snapshot_id")
    if kw:
        raise ValueError(f"unknown register_asset fields: {sorted(kw)}")
    registry.append(entry)
    return entry


def resolve_asset(registry: list[dict], asset_id: str) -> dict | None:
    """The registry entry for ``asset_id``, or None if unregistered."""
    for entry in registry or []:
        if isinstance(entry, dict) and entry.get("id") == asset_id:
            return entry
    return None


def unregister_asset(registry: list[dict], asset_id: str) -> dict | None:
    """Remove ``asset_id`` from ``registry``; returns the removed
    entry, or None when it was not registered."""
    for i, entry in enumerate(registry or []):
        if isinstance(entry, dict) and entry.get("id") == asset_id:
            return registry.pop(i)
    return None


def _id_sort_key(asset_id: str) -> tuple[int, int, str]:
    m = re.fullmatch(r"([A-Z]{1,3})(\d{2})", asset_id or "")
    if not m:
        return (len(_PREFIX_ORDER), 0, asset_id or "")
    return (_PREFIX_ORDER.get(m.group(1), len(_PREFIX_ORDER)),
            int(m.group(2)), asset_id)


def scan_asset_mentions(shot: dict, declared_ids=None) -> list[str]:
    """Asset ids a shot names in its prompt / state-chain text.

    The one rule generation and validation share (core.named_asset_ids
    delegates here): ``@ID`` mentions — plus bare legacy trio ids —
    intersected with the declared registry ids, then the keyword
    fallbacks old boards rely on (a prompt saying "character" names
    C01, a "Light list:" / "setting:" line names S01, a prop state
    chain names P01), each only when that id is declared. With
    ``declared_ids=None`` the legacy trio is assumed, which keeps
    pre-v1.9 callers behaving exactly as before."""
    declared = (list(declared_ids) if declared_ids is not None
                else list(_LEGACY_IDS))
    declared_set = set(declared)
    text = (shot.get("visual_prompt") or "") + "\n" + json.dumps({
        "start_state": shot.get("start_state"),
        "end_state": shot.get("end_state"),
        "cut_point": shot.get("cut_point"),
        "verb_task": shot.get("verb_task"),
        "start_prop_state": shot.get("start_prop_state"),
        "end_prop_state": shot.get("end_prop_state"),
    }, ensure_ascii=False)
    found: set[str] = set()
    for asset_id in MENTION_RE.findall(text):
        if asset_id in declared_set:
            found.add(asset_id)
    for asset_id in _LEGACY_BARE_RE.findall(text):
        if asset_id in declared_set:
            found.add(asset_id)
    prompt = shot.get("visual_prompt") or ""
    if "C01" in declared_set and re.search(r"character", prompt, re.I):
        found.add("C01")
    if "S01" in declared_set and re.search(
            r"light list:|setting:", prompt, re.I):
        found.add("S01")
    if "P01" in declared_set and (shot.get("start_prop_state")
                                  or shot.get("end_prop_state")):
        found.add("P01")
    return sorted(found, key=_id_sort_key)


def validate_refs(board: dict, registry: list[dict] | None = None) -> dict:
    """Check a board's asset reference chain against its registry.

    Three problem classes, mirroring the registry discipline:
    a shot referencing (or naming) an unregistered id is an error;
    a registered asset no shot references is a warning (dead weight
    in the registry, or a shot that forgot its mention); a keyframe
    whose SNAP reference disagrees with the shots' start/end
    snapshot ids is an error. ``registry`` defaults to
    ``board["assets"]``. Returns {ok, issues, errors, warnings,
    referenced, unreferenced} with issues in the ledger's
    {level, asset, msg} shape plus a machine-readable ``kind`` and,
    for shot-level issues, the 1-based ``shot`` index."""
    if registry is None:
        registry = board.get("assets", []) if isinstance(board, dict) else []
    issues: list[dict] = []

    def err(asset_id: str, msg: str, kind: str, shot: int | None = None):
        issue = {"level": "error", "asset": asset_id, "msg": msg,
                 "kind": kind}
        if shot is not None:
            issue["shot"] = shot
        issues.append(issue)

    def warn(asset_id: str, msg: str, kind: str):
        issues.append({"level": "warning", "asset": asset_id,
                       "msg": msg, "kind": kind})

    declared: dict[str, dict] = {}
    for entry in registry or []:
        if not isinstance(entry, dict) or not entry.get("id"):
            err("", "registry entry must be an object with an id",
                "bad_entry")
            continue
        aid = str(entry["id"])
        if aid in declared:
            err(aid, f"duplicate asset id {aid} in the registry",
                "duplicate_id")
        declared[aid] = entry
    shots = board.get("shots", []) if isinstance(board, dict) else []
    referenced: set[str] = set()
    snap_ids: set[str] = set()
    for i, shot in enumerate(shots):
        idx = shot.get("index", i + 1)
        for key in ("start_snapshot_id", "end_snapshot_id"):
            if shot.get(key):
                snap_ids.add(str(shot[key]))
        refs = shot.get("asset_refs") or []
        for asset_id in refs:
            referenced.add(asset_id)
            if asset_id not in declared:
                err(asset_id,
                    f"shot {idx}: asset_refs lists unknown asset "
                    f"{asset_id} — not in the asset registry",
                    "unknown_ref", shot=idx)
        for asset_id in scan_asset_mentions(shot, list(declared)):
            if asset_id not in refs:
                err(asset_id,
                    f"shot {idx}: asset_refs misses {asset_id} — the "
                    "shot names it in its prompt/state but does not "
                    "reference it", "missing_ref", shot=idx)
        # An @mention of an unregistered id is a broken reference
        # even when asset_refs never picked it up.
        text = shot.get("visual_prompt") or ""
        for asset_id in sorted(set(MENTION_RE.findall(text))):
            if asset_id not in declared and asset_id not in refs:
                err(asset_id,
                    f"shot {idx}: prompt mentions @{asset_id} but no "
                    "such asset is registered", "unknown_ref", shot=idx)
    for asset_id, entry in declared.items():
        if asset_id not in referenced:
            warn(asset_id,
                 f"asset {asset_id} ({entry.get('type', '?')}) is "
                 "registered but never referenced by any shot",
                 "unreferenced")
    # Keyframe SNAP consistency: a keyframe freezes one snapshot;
    # that snapshot must be a real shot boundary, and every shot
    # referencing the keyframe must start or end on it.
    for asset_id, entry in declared.items():
        if entry.get("type") != "keyframe":
            continue
        snap = entry.get("snapshot_id")
        if not snap:
            continue
        snap = str(snap)
        if snap_ids and snap not in snap_ids:
            err(asset_id,
                f"keyframe {asset_id} references snapshot {snap}, "
                "which no shot starts or ends at", "keyframe_snapshot")
        for i, shot in enumerate(shots):
            if asset_id not in (shot.get("asset_refs") or []):
                continue
            idx = shot.get("index", i + 1)
            boundaries = {str(shot.get("start_snapshot_id", "")),
                          str(shot.get("end_snapshot_id", ""))}
            if snap not in boundaries:
                err(asset_id,
                    f"keyframe {asset_id} freezes {snap} but shot "
                    f"{idx} spans {shot.get('start_snapshot_id')} -> "
                    f"{shot.get('end_snapshot_id')}", "keyframe_snapshot",
                    shot=idx)
    errors = sum(1 for i in issues if i["level"] == "error")
    warnings = sum(1 for i in issues if i["level"] == "warning")
    return {"ok": errors == 0, "issues": issues, "errors": errors,
            "warnings": warnings,
            "referenced": sorted(referenced & set(declared),
                                  key=_id_sort_key),
            "unreferenced": sorted(set(declared) - referenced,
                                    key=_id_sort_key),
            "assets": len(declared)}

# Licenses we can recognize by name; anything else is reported as
# "unrecognized" (a warning, not an error — the ledger records the
# claim, a human verifies unusual terms).
KNOWN_LICENSES = (
    "cc0", "public domain", "cc by", "cc by-sa", "cc by-nc",
    "pexels license", "pixabay content license", "mit", "apache-2.0",
    "model-output", "user-owned", "rights-managed", "royalty-free",
)

REQUIRED_FIELDS = ("id", "type", "source", "usage")


def validate_assets(manifest: dict) -> dict:
    """Validate an asset ledger; returns issues + a publishable verdict."""
    issues: list[dict] = []

    def err(asset_id: str, msg: str) -> None:
        issues.append({"level": "error", "asset": asset_id, "msg": msg})

    def warn(asset_id: str, msg: str) -> None:
        issues.append({"level": "warning", "asset": asset_id, "msg": msg})

    if not isinstance(manifest, dict):
        return {"ok": False, "issues": [
            {"level": "error", "asset": "", "msg": "ledger must be a JSON object"}],
            "assets": 0}
    assets = manifest.get("assets")
    if not isinstance(assets, list):
        return {"ok": False, "issues": [
            {"level": "error", "asset": "", "msg": "ledger needs an 'assets' list"}],
            "assets": 0}
    seen: set[str] = set()
    for asset in assets:
        if not isinstance(asset, dict):
            err("", "asset entry must be an object")
            continue
        aid = str(asset.get("id", ""))
        for field in REQUIRED_FIELDS:
            if not asset.get(field):
                err(aid, f"missing required field {field!r}")
        if aid in seen:
            err(aid, "duplicate asset id")
        seen.add(aid)
        source = asset.get("source", "")
        if source and source not in SOURCE_TYPES:
            err(aid, f"unknown source type {source!r}; "
                     f"expected one of {SOURCE_TYPES}")
        license_text = str(asset.get("license", "")).strip()
        if source in ("stock", "licensed", "public_domain"):
            if not license_text:
                err(aid, f"{source} asset has no license recorded — "
                         f"provenance is required before publishing")
            if not asset.get("provider"):
                err(aid, f"{source} asset has no provider recorded")
            if source in ("stock", "public_domain") and not asset.get("original_url"):
                err(aid, f"{source} asset has no original_url — the "
                         f"license claim cannot be audited without it")
        elif source == "generated":
            if not (asset.get("provider") or asset.get("model")):
                warn(aid, "generated asset names no provider/model — "
                          "model-output terms cannot be checked")
            if not license_text:
                warn(aid, "generated asset has no license note; record "
                          "'model-output: <provider> terms' explicitly")
        elif source == "user":
            if not license_text:
                warn(aid, "user-supplied asset has no rights note; "
                          "record 'user-owned' if the user holds rights")
        if license_text and not _recognized(license_text):
            warn(aid, f"license {license_text!r} is not a recognized "
                      f"license name — verify its terms manually")
        cost = asset.get("cost_usd")
        if cost is not None and (not isinstance(cost, (int, float)) or cost < 0):
            err(aid, "cost_usd must be a number >= 0")
        # v1.9 registry back-links are optional: a registry entry
        # carries its own id (str), a shot entry the ids it
        # references (list). Ledgers written before v1.9 have
        # neither field and stay valid.
        registry_id = asset.get("registry_id")
        if registry_id is not None and not (
                isinstance(registry_id, str)
                or (isinstance(registry_id, list)
                    and all(isinstance(r, str) for r in registry_id))):
            err(aid, "registry_id must be an asset id string or a "
                     "list of asset id strings")
        shots_field = asset.get("shots")
        if shots_field is not None and not (
                isinstance(shots_field, list)
                and all(isinstance(s, int) for s in shots_field)):
            err(aid, "shots must be a list of shot indices")
    return {"ok": not any(i["level"] == "error" for i in issues),
            "issues": issues, "assets": len(assets)}


def _recognized(license_text: str) -> bool:
    text = license_text.lower()
    return any(name in text for name in KNOWN_LICENSES)


def summarize_assets(manifest: dict) -> dict:
    assets = manifest.get("assets", []) if isinstance(manifest, dict) else []
    by_source: dict[str, int] = {}
    by_license: dict[str, int] = {}
    total_cost = 0.0
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        by_source[asset.get("source", "?")] = by_source.get(asset.get("source", "?"), 0) + 1
        lic = str(asset.get("license", "")).strip() or "(none)"
        by_license[lic] = by_license.get(lic, 0) + 1
        cost = asset.get("cost_usd")
        if isinstance(cost, (int, float)):
            total_cost += cost
    report = validate_assets(manifest)
    return {"assets": len(assets), "by_source": by_source,
            "by_license": by_license,
            "total_cost_usd": round(total_cost, 4),
            "publishable": report["ok"],
            "errors": sum(1 for i in report["issues"] if i["level"] == "error"),
            "warnings": sum(1 for i in report["issues"] if i["level"] == "warning")}


# Ledger source inferred from a registry asset's type (v1.9): the
# film's own named assets are generated media; a reference asset is
# the user's own image and starts life as user-owned.
_REGISTRY_SOURCE = {"character": "generated", "scene": "generated",
                    "prop": "generated", "product": "generated",
                    "keyframe": "generated", "reference": "user"}


def scaffold_from_board(board: dict, provider: str = "",
                        model: str = "") -> dict:
    """Build a ledger skeleton from a storyboard, registry first.

    Every registered asset (``board["assets"]``) gets a ledger entry
    under its registry id, source inferred from its type; then every
    shot gets a ``shot-N`` generated-video entry whose
    ``registry_id`` lists the registry ids that shot references.
    Licenses are pre-filled as claims to verify, so provenance
    starts at planning time, not publish time. A board without an
    ``assets`` registry scaffolds exactly as before v1.9."""
    shots = board.get("shots", [])
    assets = []
    for entry in board.get("assets", []) or []:
        if not isinstance(entry, dict) or not entry.get("id"):
            continue
        aid = str(entry["id"])
        atype = str(entry.get("type", ""))
        source = _REGISTRY_SOURCE.get(atype, "generated")
        referencing = [s.get("index", i + 1) for i, s in enumerate(shots)
                       if aid in (s.get("asset_refs") or [])]
        reference = entry.get("reference") or {}
        assets.append({
            "id": aid,
            "type": atype or "asset",
            "source": source,
            "provider": provider,
            "model": model,
            "license": ("user-owned" if source == "user"
                        else "model-output: verify provider terms"),
            "original_url": "",
            "usage": f"registered {atype or 'asset'} {aid}: "
                     f"{entry.get('label', '')}".rstrip(": "),
            "scene_id": "",
            "path": (reference.get("path", "")
                     if isinstance(reference, dict) else ""),
            "cost_usd": 0.0,
            "registry_id": aid,
            "shots": referencing,
        })
    for shot in shots:
        idx = shot.get("index", len(assets) + 1)
        assets.append({
            "id": f"shot-{idx}",
            "type": "video",
            "source": "generated",
            "provider": provider,
            "model": model,
            "license": "model-output: verify provider terms",
            "original_url": "",
            "usage": f"shot {idx} of the film",
            "scene_id": str(idx),
            "path": "",
            "cost_usd": 0.0,
            "registry_id": list(shot.get("asset_refs") or []),
            "shots": [idx],
        })
    ledger = {"version": "1.0", "project": board.get("title", ""),
              "assets": assets}
    # Stage traceability (v1.9): the ledger top level carries the
    # same _meta block as boards and manifests.
    from .meta import stamp as _stamp
    _stamp(ledger, stage="asset_ledger", source="scaffold_from_board")
    return ledger


def load_ledger(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def format_validation(report: dict) -> str:
    lines = [f"asset ledger: {'PUBLISHABLE' if report['ok'] else 'NOT PUBLISHABLE'} "
             f"({report['assets']} assets)"]
    for issue in report["issues"]:
        where = f"{issue['asset']}: " if issue["asset"] else ""
        lines.append(f"  [{issue['level']}] {where}{issue['msg']}")
    if not report["issues"]:
        lines.append("  (no issues)")
    return "\n".join(lines)


def format_summary(summary: dict) -> str:
    lines = [f"assets: {summary['assets']}  "
             f"total cost ${summary['total_cost_usd']:.2f}  "
             f"publishable: {'yes' if summary['publishable'] else 'NO'} "
             f"({summary['errors']} errors, {summary['warnings']} warnings)"]
    for source, count in sorted(summary["by_source"].items()):
        lines.append(f"  source {source:<14} {count}")
    for lic, count in sorted(summary["by_license"].items()):
        lines.append(f"  license {lic:<40} {count}")
    return "\n".join(lines)
