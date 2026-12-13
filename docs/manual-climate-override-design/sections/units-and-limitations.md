# Units and limitations — non-normative exposition

> Scope and status. This fragment is non-normative exposition only. It
> restates, in explanatory form, planner-owned semantics in the
> canonical spec `manual-climate-override` revision r14, design
> sections "Units" and "Limitations register", and acceptance AC14
> (ticket 01, R14/R16), continuing the T1 fragment
> `classification-and-registration.md`. It originates no semantics,
> widens none, contradicts none; where wording here and the spec
> differ, the spec governs. It describes no implementation, no
> deployment, no live inventory and makes no physical-device or
> runtime proof claim (R16 / AC16). Test oracles named here (OT1,
> OT12) are future planned scenarios, not executed results.

## 1. Unit equality and rounding (AC14/CR7-N3)

Equality is over reported numerics and mode strings exactly as
reported by the configured climate entity: the guard never converts,
rounds, clamps, or assumes a unit. Fahrenheit and Celsius instances
therefore behave identically only in the sense below; timers are
unit-independent.

Echo and intent matching use exact reported-value equality over the
effective diff set (CR3-N3 declared-at-baseline tolerance, section 2).
No tolerance band and no unit conversion are applied anywhere.

C/F parity is claimed only for exact-representable scenarios:
configured, intermediate and reported values are all exactly
representable, with exact reported-value equality in both units and a
clean trajectory. Outcomes are then identical, with only the
configured values differing (OT12 exact-representable parity
assertion; OT12 proves this case only, no universal C/F parity).

Coarse-intermediate rounding exception (CR7-N3): Fahrenheit's coarse
granularity can make an intermediate reported value fail exact
equality or the clean-trajectory test (every observation of a judged
key must be baseline-or-expected). The consequence is the fail-safe
degradation, not a wrong stand-down: the episode settles unattributed
and arms protection instead of standing down cleanly. This is a named
legitimate divergence from the Celsius counterpart, not a parity
failure; OT12 covers both branches (exact-representable parity and
the rounding-exception fail-safe assertion).

## 2. Effective-set tolerance (CR3-N3)

Matching is over the effective expected set, not the raw declared
set: expected keys settled != baseline and exactly expected. Keys a
writer declared but that are unchanged at exactly baseline are
tolerated and excluded from the effective set (declared-at-baseline
tolerance, both rule 0 safety strip and rule 1). The tolerated key
contributes no stripped key and no diff-set entry. Trajectory
cleanliness is still required over judged keys, and a foreign
excursion on a declared key makes the match ineligible. Writer
guidance remains declare-only-changed; the tolerance exists so a
routine range write declaring an already-matching bound (or the
recalc script's own registration) still matches.

## 3. Snapshot tradeoff (diagnostic only)

The persisted commanded snapshot is diagnostic-only: a settled value
equal to the snapshot, with no eligible corroborated intent, commits
unattributed and never stands down (rule 3). Snapshot retention never
extends an intent TTL. The named tradeoff: a slow but legitimate
policy writer whose echo arrives after its intent expired, or whose
intent was never corroborated, may arm protection against itself and
remain suppressed/starved until expiry or manual release. That cost
is accepted as the price of never standing down on snapshot equality
alone; snapshot equality is consistency evidence, never writer proof.

## 4. Corroboration limitation (C3/C3-GEN/C3-GEN-ID)

Stand-down requires a same-quadruple confirm record — `(w,k,g,r_reg)`,
with `rr` echoing `r_reg` — ingested before settle evaluation,
unexpired under the intent's original TTL, unconsumed. Confirm
proves writer execution plus a completed climate-write attempt
(attempt semantics; labels say matched-corroborated), not sole
causation of the first state change.

Consequences, each fail-safe false-hold rather than false stand-down:

- Uncorroborated writer false-hold: writers that do not implement
  confirm (legacy/manual slot fills, confirms without `g` or without
  `rr`, confirms with non-canonical `g`/`rr`) never corroborate. Their
  clean echo commits unattributed with protection retained until
  expiry or manual release. There is no coincidence stand-down: a
  coincidental user edit to the expected value, without the matching
  writer's same-quadruple confirm, never stands down. This supersedes
  the earlier CR3-N5 stand-down exception.
- Stale-generation / stale-stamp confirm rejection: a delayed confirm
  for expired/consumed/evicted predecessor A (`g_A,r_A`) never
  corroborates reused-`(w,k)` live B (`g_B,r_B`), however clean B's
  trajectory — `(w,k)` reuse never inherits predecessor corroboration.
  A restored-counter remint reusing `g_A` at a fresh later epoch
  `r_B` is likewise quadruple-mismatched by a stale `(g_A,r_A)`
  confirm (stale-generation and stale-stamp rejection,
  `confirm-generation-rejected`, ack-discarded).
- Duplicate-mint rejection M1/M2: slot-visible duplicate mints are
  rejected by M1 (candidate `g` equals the `g` of any slot-standing
  record, intent or confirm). Same-canonical-epoch pair-maxg
  duplicates are rejected by M2: canonical mint epoch E == recorded epoch with candidate `g <= recorded maxg`, or canonical mint epoch
  E below recorded epoch (clock regression). Rejection is detectable,
  writer unregistered, seq increment consumed as a gap, sampled E
  discarded, pair byte-unchanged — never a wrap or reuse.
- Pair-only bound (CR12-N1): generation-highwater holds exactly one
  canonical `epoch:maxg` pair, worst case 21 chars (<=10 epoch digits
  + colon + <=10 maxg digits) under its 255 bound, at any
  writer/mint count within a TTL window, never pruned. There is no
  overflow-by-count rejection path in r13/r14 because pair length is
  count-independent.
- Identity-nonrepeat window, no same-second exception: the operation
  identity `(w,k,g,r_reg)` must not repeat while any predecessor
  intent, confirm, orphan buffer entry, or ack for it remains
  actionable. Because `r_reg` is the run's single canonical mint
  epoch E (sampled exactly once before dedup and seq persistence),
  an exact repeat necessarily has candidate E == predecessor `r_reg`
  and is caught by same-epoch M2, or E < recorded epoch by
  clock-regression M2; at a later epoch `r_reg` differs and quadruple
  corroboration distinguishes it. No same-second exception remains —
  the restored r11 bounded same-second residual is superseded.
- full-lineage rollback boundary: the sole named boundary is a full
  lineage rollback rewinding seq + highwater + slots + snapshot
  together. That equally rewinds/erases predecessor evidence (guard
  orphan memory is cleared on restart), so no actionable predecessor
  survives in restored state to corroborate falsely. A seq-only
  restore is not this boundary: it is rejected by M1/M2.
- Clock-regression fail-closed cost: while a mint run's canonical
  mint epoch E is below the recorded highwater epoch, registration
  rejects fail-closed (M2; `E == 0` likewise rejects
  `generation-highwater-rejected` and never writes `0:<g>`). Holds
  and deadlines keep their backward-clock extends semantics;
  registration resumes when a later run samples E at or above the
  recorded epoch. Highwater-unparseable states (including the
  iff-grammar rejects, section 5) also reject mints fail-closed until
  the defined operator reset — visible false-hold cost, never a
  coerced pass.
- Seq-persistence failure (CR12-N3/C3-GEN-ID): seq write/read-back
  failure inside a mint run rejects that mint
  (`generation-seq-write-failed`): no fill, no pass/`(g,r_reg)`, no
  highwater update, and the sampled canonical epoch E is discarded
  with the highwater byte-unchanged. Every retry is a new serial run
  taking a fresh E sample; a landed-but-unreadable write is a consumed
  gap, never an issued identity. A compliant writer lands no climate
  write on this failure and treats itself unregistered.

## 5. Pair grammar, zero-history and reset cost (CR13-N1/CR12-N1/N2)

Canonical pair grammar: `epoch>0 iff maxg>0`. The only zero-history
values are the EMPTY string and the canonical sentinel `0:0`, both
logically `(0,0)`; empty-highwater zero-history is a probe pass with
no probe write, and the first fresh mint writes the canonical pair
(CR12-N2). Shape-canonical but impossible pairings are
`generation-highwater-unparseable` rejects at probe and at
mint/confirm parse-checks, never coerced and never disabling M2:
rows `0:0` pass / `0:5` reject (`0:<maxg>=1`) / `5:0` reject
(`<epoch>=1:0`) / `5:1` pass. Cost of the unparseable/reset state:
fills are rejected fail-closed (false-hold class, visible probe/log
naming) until the defined operator reset — set empty (preferred) or
`0:0` only when script now is beyond the recorded epoch + TTL (or
beyond every slot-standing `r` + TTL when no epoch is readable) and
slots are empty. No overflow-by-count event exists.

## 6. Dedup limitations (CR10-N1, CR11-N1)

CR10-N1 dedup stale-stamp limitation: the register dedup scan
considers only unexpired, still-standing intent records (`cf`
absent) at canonical epoch E, matched by `k`, first wins. Confirm
records and expired-unswept intents are never dedup targets and their
stale `(g,r)` is never returned as a pass; a confirm-occupied slot
therefore mints fresh B returning `(g_B,r_B)` asserted != the stale
confirm stamp.

CR11-N1 consumed-window residual: dedup is slot-view only and cannot
see guard settle consumption across queues. A guard-consumed intent
whose ack-clear has not yet executed (dropped/delayed ack, recovered
by periodic re-request) still dedup-matches by `k` and returns the
consumed stamp as a pass. The complying writer's write then lands
unattributed and its consumed confirm is rejected — false-hold only
(until expiry/manual release), never false stand-down and never a
second corroboration (OT1 oracle). The window is bounded: it opens
at guard consumption and closes at the earliest of ack-clear
execution, slot eviction/replacement, or intent expiry.

## 7. Canonical-form limitation (OQ-GCANON)

Every generation/stamp field (`g`, `r`, `rr`, generation-seq,
highwater fields) must be canonical decimal — exactly `0`, or a
nonzero digit followed by digits; `g`/`r`/`rr`/seq <=10 digits,
minted `g >= 1` — and all comparisons are exact string comparisons
on validated canonical forms. Non-canonical fields (leading zeros,
`g=0`, empty, non-digit, over 10 digits) are malformed at ingestion
and ack-discarded, never integer-coerced into equality; the affected
writer is unregistered/uncorroborated fail-safe. Sole stated
normalization exception: a provisioned leading-zero generation-seq
is normalized at startup probe by one pre-baseline script probe-mode
invocation (script sole seq writer; unparseable/over-10-digit seq is
a named config error with fills rejected; exhausted at `9999999999`
mints rejected no-wrap).

## 8. C2 empty-slot bound

Crash bound (C2): an ack-cleared slot is unrecoverable by scan — the
guard cannot reconstruct an intent from an empty slot. If a crash
after ack-clear and before settle also lost the ingested mirror,
stand-down eligibility is lost and the episode commits unattributed:
fail-safe, never false stand-down. Crash before the ack request/run,
or mid-ack, is instead recovered by scan re-ingestion / exact-match
re-ack of the still-standing payload.

## 9. Remaining limitations register (each with consequence)

- Integration-dependent attribution / writer-context availability:
  trigger-context manual confirmation exists only when the integration
  supplies a user identifier; absence is never proof. Corroboration
  via confirm record does not depend on writer-context availability.
  Unverified here (later-ticket spike); degradation is unattributed.
- Optional safety/entity mapping gaps: unknown-safety is treated as
  active — unknown/unavailable/None/missing or unmapped safety defers
  discharge indefinitely (visible pending + error per retry) and never
  cancels or extends a committed deadline. Permanently unknown safety
  therefore holds release pending until it clears or a human acts.
- Dropped runs: no never-dropped claim. A dropped register run leaves
  the writer unregistered (fail-safe unattributed); a dropped confirm
  run leaves the write uncorroborated (false-hold); a dropped ack run
  is recovered by periodic re-request. An intra-interval safety pulse
  may miss its log line, and periodic re-diff/slot-scan ordering
  (CR3-N2) bounds recovery to the periodic interval subject to
  ordering limits.
- Epoch sentinel spike: the cleared hold-until sentinel is exactly
  `1970-01-01T00:00:00` (date+time mandated). Runtime acceptance of
  the epoch value is unverified; rejection degrades to mirror-retry
  behaviour (mirror authoritative, retry on subsequent guard events),
  never to a shortened or invented deadline.
- Length provisioning spike (CR3-N1): slots, commanded-snapshot and
  probe helpers are mandated `min=0/max=255` in YAML, UI instructions
  and the name-and-default table; provisioning/UI exposure itself is
  unverified. A non-conforming default `max=100` silently drops
  over-length payloads at the helper, which the script fill/snapshot
  read-back detects as a visible failure (writer unregistered /
  snapshot unverified) rather than a silent pass.
- Recalc honesty: policy recalculation outcomes are trusted only via
  matched correlation + result; silence is timeout-bounded and a
  false `ok` is a visible policy defect under its correlation id.
  Discharge remains repeat-safe, never exactly-once across crashes.
- Sensor latency: hold-active propagation lag bounds attribution
  exclusion — a raced ordinary write after episode start cannot stand
  down and, unless quadruple-corroborated matched, its transitions
  count for attribution; lag delays stand-down, never shortens a hold.
- Slot integrity vs bypass writers: nonparticipants cannot be blocked;
  only schema-valid stamped slot entries ingest. Ineligible or
  uncorroborated evidence degrades unattributed-armed, never
  falsely-policy. Out-of-contract writes to seq/highwater by
  non-script actors void the sole-writer premise and degrade
  fail-safe only insofar as execution-time re-reads reject
  unparseable/non-canonical content.
- Downstream and fan-only-safe internals: whether a downstream action
  honours `request_parameter` and the 0 stop-now contract, and what a
  declared fan-only-safe action actually writes, are contract-specified
  but unverifiable here; a misdeclared fan-only-safe action writing
  setpoints is an unverified risk the guard cannot inspect.
- Deep clock changes beyond mint regression: backward jumps extend
  holds/deadlines (fail-safe), forward jumps expire/reconcile at the
  next check; both are documented behaviour, not proof of wall-clock
  sanity.

All else degrades unattributed-armed, never falsely-policy or
falsely-manual, and nothing in this fragment claims implementation,
deployment, live inventory, or physical-device proof (R16/AC16).
