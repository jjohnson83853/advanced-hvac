# Lifecycle, persistence, safety and release — non-normative exposition

> Scope and status. This fragment is non-normative exposition only. It
> restates, in explanatory form, planner-owned semantics in the canonical
> spec `manual-climate-override` revision r14, design sections "Hold
> lifecycle and persistence", "Safety", "Helper failure, probe,
> dispatcher" (periodic/dispatcher parts) and "Lifecycle, concurrency,
> failure", and acceptance AC4, AC6, AC8 (ticket 01). It originates no
> semantics, widens none, and contradicts none; where wording here and
> the spec differ, the spec governs. It describes no implementation,
> no deployment, no live inventory and makes no physical-device or
> runtime proof claim (R16 / AC16). Classification-before-settle and
> the registration medium are the T1 fragment's subject and are cited
> here only where lifecycle/release joins them. All terms below are
> spec terms cited by their anchors.

## 1. Committed rule vs tentative rule (CR-H2, CR2-N3; AC4)

The committed deadline is `hold-until` (an `input_datetime`,
date+time), written only at settled commit, at release consumption
(epoch sentinel `1970-01-01T00:00:00`), and at startup reconciliation.
Derived active has no second flag: an episode is open OR a committed
deadline is in the future. The tentative deadline is different and
weaker: while provisional, tentative = last-edit + hold minutes,
derived in memory / via the derived sensor from the persisted
last-edit, never stored and never written to the committed helper.
Provisional protection is therefore never reported as a committed
deadline (R3/R4; AC4 observable: committed `hold-until` equals
attribution time + configured hold minutes, default 120, only after
settle; tentative equals persisted last-edit + hold minutes while
provisional).

Commit rule: only a settled verdict that commits (manual-evidence /
unattributed, including rule-4 eligible-but-uncorroborated and
rule-0 safety-only-negative remainders as classified in T1) writes
attribution time + hold minutes. Attribution time excludes transitions
attributable to a pending ingested intent only when that intent is
quadruple-corroborated — the wrong-generation / wrong-stamp confirm
never excludes attribution (T1 §4–5; AC4). A C1 recovery with
returned `== L` restarts the settle timer without moving last-edit,
so it delays the verdict but never extends the tentative instant on
that account (AC4). A corroborated rule-0/rule-1 stand-down discards
the tentative deadline and leaves any committed deadline
byte-unchanged (OT8 safety settle: committed byte-unchanged; OT8c:
in-window quadruple-corroborated safety extends nothing past manual
attribution — see §6).

Restart (CR-M3, AC4): provisional state, attribution-pending and
last-edit persist across restart, as do the committed deadline and
the guard-state tokens (§2). The first valid observation after
startup becomes the baseline; a startup settle timer runs one settle
window from that baseline. A qualifying change after baseline starts
a fresh normal episode superseding the restarted one; startup slot
ingestions are new and may match only that fresh post-baseline
episode, never the restarted episode. If the startup settle expires
with no post-baseline episode, the restarted provisional settles
unattributed (pre-restart intents are memory-only, so rule 1 is
unreachable; the snapshot is diagnostic) and commits
last-edit + hold — with missing/corrupt last-edit, baseline time +
hold plus an error log. If that derived instant is already past,
there is no commit; the startup release path (§4) runs instead.
Reconnect/startup baseline establishment classifies nothing (except
the restarted-provisional startup settle and vacancy resync in T3);
reconnects do not arm.

## 2. Composite state tokens (CR3-N4; AC4, AC8)

Committed deadline and open episode are orthogonal. During `held`, a
new qualifying edit opens a composite `provisional+held` state: the
tentative instant comes from the episode's last edit, the committed
deadline stays byte-unchanged until settle, and expiry reconciliation
keeps running underneath the episode. Guard-state text therefore
encodes two separate tokens:

- Protection token: `idle` / `provisional` / `held` /
  `provisional+held` / `released`.
- Discharge token: `none` / `recalc-pending` plus coalesced count
  plus correlation (when an attempt is in flight).

Restart resumes both halves: `provisional+held` restarts as such,
with the startup-settle rules of §1 applying to the episode half.
Persisted state (§1, AC8/AC9 boundary) includes the committed
deadline, last-edit, attribution (incl. `attribution-pending`), the
guard-state tokens, snapshot, release-request, the 8 un-acked slots,
`recalc-result`, and the per-attribute `(B, L, avail)` mirror (T1 §3).
Slots survive restart and startup ingestion; ingested intents are
memory-only (hence the restarted-provisional rule above).

## 3. Expiry-during-episode: supersede and stand-down targets (CR3-N4; AC4, AC8)

Expiry-during-episode is the CR3-N4 composite case. When the
committed deadline expires while an episode is open, expiry
detection is never suppressed by the episode: an obligation is
created, the committed deadline is consumed, and discharge is
deferred while the episode remains open. The episode itself is not
cancelled and settles normally. The settle verdict then picks the
target state:

- **Settle commits (supersede):** the new deadline from attribution
  supersedes the pending expiry obligation. The supersede is logged
  (`superseded-by-new-commit`), the coalesced count is retained for
  audit, no discharge runs under the new hold, and the new expiry
  later creates a fresh obligation. Protection is `held`; there is
  no protection-ended, because derived active never fell.
- **Settle stands down, committed already consumed:** no protection
  remains, so the target is `idle` (carrying the `recalc-pending`
  discharge token if the expiry obligation is still deferred),
  protection-ended fires once at the true-to-false transition, and
  the deferred discharge then runs.
- **Settle stands down, committed still standing:** only the
  tentative deadline is discarded; the target is `held` with the
  committed deadline byte-unchanged.
- **Manual/vacancy release during an episode** cancels the episode
  and any standing committed deadline together and coalesces the
  obligations into one discharge (§4–5); `provisional+held` counts as
  one obligation, not two.

## 4. Release events and coalescing/retry (CR-M1; AC8)

There are exactly four release events, each creating one release
obligation:

1. **Committed expiry** by timer or periodic check while `held` or
   `provisional+held` (CR3-N4: the episode never suppresses
   detection; §3).
2. **Manual release-request edge consumption:** on a provisional
   episode it cancels the episode (tentative discarded, settle
   stopped, episode eligibility void); on `held` it consumes the
   deadline. The guard consumes the request, clears any deadline,
   and resets the helper off; the press stays on until consumed
   (producer obligation).
3. **Vacancy explicit-off cancellation** of provisional, held, or
   both (T3 owns the domain table; `provisional+held` is one
   obligation).
4. **Startup reconciliation:** a committed deadline already past
   while `held` / `provisional+held` / `recalc-pending`, or a
   restarted provisional whose derived instant is already past
   (no commit, §1).

Schedule boundaries never release. Release while the climate is
unavailable consumes the deadline and defers discharge until a valid
baseline exists.

**Coalescing (CR-M1).** Obligations arising under any deferral —
safety active/unknown (§6), no baseline, a discharge already in
progress, a failed discharge awaiting retry, or a CR3-N4 episode open
over an expiring committed deadline — coalesce into one persisted
`recalc-pending`; each obligation increments the logged count in the
guard-state text. When all deferrals clear, one fresh calculation
discharges the whole set. That single discharge is equivalent to
per-event discharge because recalculation is a pure function of
current inputs with no-op-if-equal semantics (§7). An obligation
with no deferral discharges immediately and is not retroactively
coalesced with later obligations. Consumption precedes discharge:
the deadline (if any) is cleared first, and the persisted
`recalc-pending` is what the discharge drains.

**Released and retry.** A successful discharge with no episode open
and no committed deadline standing leaves the persisted `released`
protection state: it emits nothing, and the next qualifying episode
goes to `provisional` as usual. (That `released` is subject to the
open-episode target rule in §7: a result-ok arriving while an
episode is open closes the discharge without entering `released`.)
A failed discharge retains `recalc-pending` and retries after 60 s
(configurable, minimum 10 s), repeating with an error log per
failure and a success log on recovery. There is no tight retry
loop. **Repeat-safety (R8/AC8):** recalculation must be safe to
repeat — a crash may repeat a discharge, and the design claims no
exactly-once semantics across crashes; the fresh-calculation
contract (never restore a cached setpoint) is what makes repetition
harmless.

## 5. Safety predicate, priority and deferral (CR-H5, CR-L1; AC6)

Safety-unknown is active. The predicate is: active iff the state
equals the configured `active_state` (defaults `binary_sensor` /
`switch` = `on`); another domain without an explicit `active_state`
is a probe config error and is treated as active. Unknown,
unavailable, `None` and missing all evaluate active. Safety is clear
only when every configured entry is known-inactive. Priority follows
configured order: the earliest active-or-unknown entry is the logged
deferral cause and the tie-break (AC6). Discharge is deferred while
any entry is active-or-unknown; a permanently unknown safety leaves
an indefinite, visible pending discharge with an error per retry.
Safety itself never cancels, extends or writes the committed
deadline — it bypasses/affects ordering only (R6). The asymmetry is
deliberate: unknown safety blocks discharge, unknown occupancy is
neutral (T3).

## 6. Rule-0 gate: quadruple-corroboration for registered safety (CR2-N3, CR3-N3, C3/C3-GEN/CR10-N2; AC6)

Registered safety reaches the episode through settled-precedence
rule 0 (T1 §5), and its gate is quadruple-corroboration: the pending
safety intent must be corroborated by the same-`(w,k,g,r_reg)`
confirm record ingested before settle evaluation, evaluated in
configured safety priority order. A quadruple-corroborated in-window
safety intent strips and consumes its changed keys (partial safety
writes, including declared-at-baseline tolerated keys, never arm via
rule 4/fallback attribution on that account), discards the tentative
safety contribution, and leaves any remainder to commit on its own
attribution; safety-only clears the tentative and commits nothing,
committed byte-unchanged. The rule-0 quadruple-corroboration gate is
all-or-nothing per intent: an uncorroborated safety-shaped write —
including a wrong-generation or wrong-stamp confirm — is not
stripped, so the whole episode commits unattributed and may arm;
that false-hold is the named fail-safe cost (AC6). An unregistered
safety write likewise commits unattributed — the documented
limitation for the unregistered case only (AC6, AC14). Release
occurring while safety is not clear is deferred/coalesced per §4–5;
clear with no other deferral lets the discharge run.

## 7. Recalc interface: correlation, timeout, stale, result-ok-open (CR2-N7; AC8)

Division of ownership: the guard owns scheduling, correlation,
timeout and retry; policy owns the computation. The guard calls
`recalc_action` with a `correlation_id` (`r` + epoch ms + attempt
sequence, persisted while in flight), reason codes, the coalesced
count, and the instance. Policy re-reads its inputs, computes a
fresh value (never a cached-setpoint restore), and registers a
comfort intent through the same sequence as any writer: register,
hold-check, write only if target `!=` current reported and the hold
permits, then — the same-quadruple confirm step — confirm after any
write with its returned `(g, r_reg)`. If no write is needed, no
episode is expected and the confirm step is skipped. Policy writes
`recalc-result` `{correlation, status ok/error}` and is its sole
writer; the guard is the sole clearer, only after consuming a
match.

Result handling, all keyed on correlation:

- **Match ok:** discharge per the target rule — `released` iff no
  episode is open and no committed deadline stands; otherwise the
  discharge closes with protection unchanged and the duration
  logged. **Result-ok-open-episode rule (CR3-N4, AD-25):** an ok
  result arriving while an episode is open closes the discharge
  (correlation cleared, obligation satisfied) but never enters
  `released` and never touches the episode; protection stays
  `provisional` / `provisional+held`, and the episode's own settle
  then targets `held` (commit) or `idle` with no new obligation
  (stand-down, protection-ended then). The guard does not start or
  retry a discharge under a foreign open episode; an in-flight
  attempt whose own write opened the episode completes via its
  result or timeout (the manual-join schedule (f) in "Lifecycle,
  concurrency, failure").
- **Match error:** a failed attempt — pending retained, retry per
  §4 with a fresh correlation; never a re-call within one attempt.
- **Stale:** a non-matching result is ack-cleared, warned, and
  ignored.
- **Timeout:** no matching result within the timeout (default 30 s,
  configurable 10–300 s) fails the attempt; a late result is stale.

Startup joins: a persisted result matching the persisted in-flight
correlation is consumed first (ok discharges per the target rule,
no new call); an in-flight attempt with no result counts as failed
at startup and is retried. A missing `recalc_action` is a probe
error: obligations stay pending and are retried periodically while
classification continues. A false `ok` is a policy defect, visible
by correlation — the guard does not second-guess a matched result.

Clock jumps interact as documented: a backward jump extends holds
(fail-safe) and a forward jump expires/reconciles at the next check.
Mint-side clock regression is separate (T1 §8): registration fails
closed while the canonical mint epoch `E` is below the recorded
generation-highwater epoch, and resumes when a later run samples
`E` at or above it.

## 8. Periodic recovery and concurrency boundary (CR3-N2, C1, CR7-N1/C1 ticks; AC8)

All guard events (climate, occupancy, safety, timers, manual
release, startup, reconnect, slot change, confirm slot change,
recalc-result, periodic, probe) run serially in arrival order in one
queued dispatcher (guard queue bound 50); ingestion check +
ack-request + episode check-match-consume happen in one guard event
with no double-consume. There is no never-dropped claim: the
platform may silently drop beyond the bound, dropped climate diffs
coalesce into the current episode (fail-safe arm, error logged), a
dropped register run leaves the writer unregistered (fail-safe
unattributed), a dropped confirm is uncorroborated fail-safe, and a
dropped ack is recovered by the periodic path below.

Periodic re-evaluation (default 60 s) recovers durable state: it
re-reads the safety predicate, occupancy, the persisted-until-
consumed release-request, deadlines and `recalc-pending`, and —
CR3-N2 — additionally:

- **Re-diff (CR3-N2):** qualifying attributes are re-diffed through
  the shared per-attribute transition function (recovery precedence,
  then unseen, then duplicate — T1 §3). A periodic-discovered C1
  RECOVERY (`avail=false` → valid for a diff-set attribute, returned
  `== L` included) restarts settle exactly once at discovery with
  last-edit unchanged; later duplicate ticks (`avail=true, == L`)
  never re-reset settle, even when the value differs from baseline
  and sits in the diff set (CR7-N1 preserved). A periodic-discovered
  unseen change (`avail=true`, valid `!= L`) opens/joins the episode,
  updates last-edit and resets settle once at discovery.
  Current-`None` ticks set `avail=false` and never reset settle,
  never count as unseen, and never overwrite `L`; an open episode
  therefore survives repeated periodic ticks (including settle
  longer than the periodic interval) and settles at its normal
  expiry. Dropped climate events, including dropped returns after a
  `None` interval, recover within one interval subject to ordering
  limits.
- **Slot-scan:** slots 1–8 are scanned, un-acked entries are ingested
  per the slot protocol, ack is re-requested (exact-match, via the
  register script) for already-ingested payloads still standing, and
  the orphan-confirm buffer is swept at confirm-stamp+TTL. The scan
  never clears slots directly and cannot recover an ack-cleared
  empty slot — the bounded C2 loss: empty scan is a no-op and
  stand-down is lost fail-safe unattributed (T1 §7). A late ingestion
  after the writer's climate write may be ordering-ineligible and
  settle unattributed fail-safe.

Boundary: a safety pulse that activates and clears between checks
leaves no durable effect (stateless bypass; deferral re-reads current
state) and only its log line may be absent. Unavailable climate
freezes classification under the `None` rules (T1 §3) while wall
deadlines still pass and reconcile on reconnect; helper write
failures retry from the authoritative mirror on each subsequent guard
event (T3/dispatcher detail). Recalculation repeat-safety (§4) is
what bounds the crash-recovery cost of this periodic machinery: no
exactly-once discharge is claimed across crashes.

## 9. Traceability (AC4, AC6, AC8)

Committed-vs-tentative, restart persistence and CR3-N4
supersede/stand-down targets: AC4 (R4). Safety predicate with
unknown-is-active, priority deferral cause, rule-0
quadruple-corroboration gate and no-cached-restore: AC6 (R6). The
four release events with schedule exclusion, coalescing count,
`released` subject to the open-episode target rule, recalc
correlation/timeout/stale handling, 60 s retry, repeat-safety, and
periodic CR3-N2 re-diff + slot-scan with C1 recovery ticks: AC8 (R8).
Exclusions (no implementation/deployment/live proof) per R16/AC16.
