# Mechanism Retirement Review（机制退役审查）

Every guardrail in PromptForge was added to stop a real failure.
Guardrails also rot: models improve, workflows move on, and a check
that once caught real defects can decay into noise that everyone
learns to ignore — at which point it costs attention and buys
nothing. This review exists so mechanisms retire on evidence, not
on fashion, and so no mechanism lives forever just because nobody
dared to touch it.

Method note: the scheduled, evidence-based retirement of agent
mechanisms follows the operations discipline of
muse-agent-operations-kit (mechanism retirement review: judge each
mechanism by its effect evidence, its running cost, and its
retirement conditions on a fixed cadence). The checklist and the
inventory below are PromptForge's own.

## Cadence

- **Every quarter**, or
- **At every major version** (x.0 / x.5 boundary), whichever comes
  first.
- A mechanism that starts producing false positives in real use
  (blocked good work, ignored warnings) is reviewed immediately,
  out of cadence.

## The review checklist

For each mechanism in the inventory, answer all five questions with
evidence, not impressions:

1. **Effect evidence** — What did it catch or change in the review
   period? Name concrete instances: a blocked generation, a defect
   found before spend, a score that moved a decision. Test coverage
   alone is not effect evidence; it proves the mechanism runs, not
   that it matters. A mechanism with zero catches in two consecutive
   periods is a retirement candidate.
2. **Cost** — What does it cost to keep? Lines of code and test
   surface, runtime, false-positive friction (good work blocked or
   delayed), and the cognitive load of one more verdict to read.
3. **Overlap** — Does another mechanism now cover the same failure?
   (Example shape: a strict lint rule whose failure mode the dry
   run's dialect group already blocks.) Overlapping mechanisms
   merge; the survivor keeps the stricter evidence trail.
4. **Retirement condition** — Was a condition written when the
   mechanism landed ("retire when models natively X")? Has it been
   met? If no condition exists, write one now — a mechanism without
   a retirement condition is reviewed as guilty until proven
   useful.
5. **Verdict** — one of:
   - **Keep** — evidence of effect outweighs cost; set the next
     review date.
   - **Merge** — fold into the overlapping mechanism; keep the
     stricter behaviour, delete the duplicate surface.
   - **Retire** — run the retirement procedure below.
   - **Watch** — evidence is thin but the failure it guards is
     expensive; keep for exactly one more period with a named
     evidence-gathering action (e.g. log every catch).

## Retirement procedure

1. Announce in CHANGELOG under the next release: mechanism name,
   evidence summary, verdict, and what replaces it (or "nothing —
   the failure mode is gone because …").
2. Keep the **reader** side for one full version: old boards,
   manifests and ledgers carrying the mechanism's fields must stay
   loadable (PromptForge artifacts are files users keep).
3. Remove the **generator** side (stop emitting, stop gating),
   then the validator side one version later.
4. Update the eval suite: cases that only exercised the retired
   mechanism are removed in the same change; cases that caught real
   regressions move to the surviving mechanism.
5. Update docs and the inventory below in the same commit. A
   retired mechanism stays in the inventory table, marked retired
   with its date and reason — the table is a record, not just a
   roster.

## PromptForge mechanism inventory

Fill one row per mechanism at each review. "Evidence" names the
strongest concrete catch or the metric that moved; "Retire when"
is the condition written *before* the next review, so the next
review judges against a pre-committed bar.

| Mechanism | Since | Effect evidence (this period) | Cost | Retire when | Verdict / next review |
|---|---|---|---|---|---|
| 18-item prompt lint | v1.0 (18 items since v1.7) | _fill at review: shots repaired before generation_ | _fill_ | Target models natively reject structurally incomplete prompts | Keep / next quarter |
| Narrative gate N1–N5 | v1.7 | _fill: boards blocked for dead story spine_ | _fill_ | Storyboards are generated with verified beat structure by default | Keep / next quarter |
| Dialect validation (Seedance/Kling/Veo/Sora) | v1.3 | _fill: over-limit prompts caught pre-submit_ | _fill_ | Providers return structured, actionable limit errors at submit time | Keep / next quarter |
| State / SNAP / prop continuity contracts | v1.1–v1.5 | _fill: seam defects caught by validators_ | _fill_ | Generation models hold identity+state across cuts natively | Keep / next quarter |
| Vividness + Tier-0 aesthetic scores | v1.4 | _fill: stiff shots repaired in auto loop_ | _fill_ | Aesthetic failure stops being the top QC rejection reason | Watch / next quarter |
| Budget guard gates (threshold / cap / reserve) | v1.8 | _fill: over-cap actions refused_ | _fill_ | Paid generation moves behind provider-side hard caps users control | Keep / next quarter |
| Asset license ledger | v1.8 | _fill: unlicensed assets blocked from publish_ | _fill_ | Every asset source ships machine-readable provenance by default | Keep / next quarter |
| Segment checkpoints (SHA-256 resume) | v1.8 | _fill: segments resumed instead of re-run_ | _fill_ | Generation becomes cheap enough that full re-runs cost less than bookkeeping | Watch / next quarter |
| Compilation dry run (error blocks generation) | v1.9 | _fill: packs blocked before spend; static-word false positive found & fixed at integration_ | _fill_ | The individual validators gain release semantics of their own | Keep / next quarter |
| Casebook technique injection (`--reference`) | v1.9 | _fill: reference cases used in real productions_ | _fill_ | Fewer than one case in ten is ever referenced across two periods | Watch / next quarter |
| `_meta` stamps + director gate (≤2 rounds) | v1.9 | _fill: artifacts traced to stage/round in real handoffs_ | _fill_ | Review state lives in a system every consumer already reads | Watch / next quarter |
| Asset registry + reference chain (`@ID`) | v1.9 | _fill: unregistered mentions caught by check-refs_ | _fill_ | Models resolve named assets without an explicit registry | Keep / next quarter |
| Panel-grid preview (6/9, review badges) | v1.9 | _fill: grid used in real review/print workflows_ | _fill_ | Review moves entirely to interactive tooling | Watch / next quarter |
| Skill safety checker scoring | v0.1 | _fill: risky skills flagged before install_ | _fill_ | Skill registries publish verified safety scores users trust | Keep / next quarter |
| Eval suite (declarative regression cases) | v1.3 | _fill: generator regressions caught by CI_ | _fill_ | Never fully — shrink only when a kind's generator is retired | Keep / next quarter |

## Review record

| Date | Reviewer | Mechanisms reviewed | Verdicts changed | Notes |
|---|---|---|---|---|
| _first review due at v1.9 release_ | | | | Inventory seeded at v1.9; evidence columns start empty on purpose — the first review fills them from real use, not from launch-day optimism. |
