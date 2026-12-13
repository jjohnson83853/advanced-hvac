# Observability — non-normative exposition

> Scope and status. This fragment is non-normative exposition only. It
> restates, in explanatory form, planner-owned semantics in the canonical
> spec `manual-climate-override` revision r14, design section 7
> "Observability" and acceptance AC17 (R9, ticket 01), continuing the T1
> fragment `classification-and-registration.md` and the T2 fragment
> `lifecycle-release-safety.md`. It originates no semantics, widens none,
> and contradicts none; where wording here and the spec differ, the spec
> governs. It claims no implementation, deployment, live inventory, or
> physical-device proof (R16 / AC16). Event names below are spec terms
> cited by their anchors; listing an event contracts its future
> visibility, it does not assert any event has occurred.

## 1. Logging schema: ship the existing logger, add no stack (AC17)

Scale (spec §7): a blueprint-only future HA automation with no new
log/metric/trace/dashboard stack. Records go through the HA logger into
the existing hom-assistant shipping path. Every guard log record carries
the section-7 fields: UTC time, level, service, environment
`home-assistant`, blueprint version, event, message, instance id, guard
state before/after (the protection token and the discharge token,
T2 §2), attribution where applicable, committed/tentative deadlines
where applicable, coalesced count, correlation id, slot index, and
duration ms for calc/service events, plus a structured error where one
applies. Causality is reconstructed from those fields, not from traces
(§6).

Privacy boundary (spec §7, CR3-N1/C3-GEN): never log credentials, tokens,
or setpoint values. Slot/confirm/malformed events log attribute names,
writer id, idempotency key, generation token, and slot index only —
never expected values. Generation-seq normalization logs digit counts
only. Read-back failures log slot index, writer id, key, and lengths
only, never values (T1 §7). Helper failures name the helper, with the
mirror authoritative, never a value-bearing dump.

## 2. Classification events: eligibility and corroboration (AC17, AC3/AC5)

Each settled verdict is observable at its spec-named points: provisional
armed (tentative-only — the tentative deadline is in memory, never
written to the committed helper), committed settle, tentative discarded
on stand-down, settled confirmed, stood down corroborated,
safety-subset stripped (including declared-at-baseline tolerated keys,
rule 0, T1 §5), and commit attribution (the attribution time and label
written at commit). Eligibility is logged as a distinct signal from
corroboration: an eligible-but-uncorroborated match is not a stand-down.

- **Intent matched corroborated** (`intent matched corroborated`):
  the same-quadruple confirm — the `(w,k,g,r_reg)` quadruple, `rr`
  echoing `r_reg` — was ingested before settle evaluation (T1 §7).
  Corroborated stand-down is a warning (§5); attempt semantics only —
  the writer ran and completed its climate write call, not proof of sole
  causation.
- **Uncorroborated-match retained** (`intent-match-uncorroborated`,
  C3 incl. coincidence): eligible shape, no same-quadruple corroboration
  (no/failed/late/dropped confirm, wrong generation or wrong stamp).
  Protection is retained and the episode commits unattributed; a
  coincidental user edit to the expected value lands here too. This is
  the uncorroborated-match event named in T7/AC17.
- Snapshot diagnostic: settled-equals-snapshot without an eligible
  intent logs the snapshot diagnostic and commits unattributed (rule 3,
  T1 §5); snapshot equality never stands down.
- Settle-blocked and recovery signals: settle blocked while a diff-set
  attribute is `avail=false`; settle restarted on C1 recovery, carrying
  the last-edit-unchanged flag when the returned value `== L` (T1 §3);
  attribution-pending restored and startup settle expired at restart,
  baseline established (incl. vacancy resync / no-baseline) without
  classification.

## 3. Slot-protocol events: ack, confirm, generation (AC17, AC5)

The serialized C2 transaction (script sole mutator, guard sole ack
requester, T1 §7) is observable at each step:

- **Slot ack-request** (`intent ingested ack-requested`): the guard
  records an intent and triggers script ack mode with slot index plus
  the exact payload identity (generation token = full payload string);
  the guard log carries slot/writer/`r`/`i`/`x`, never expected values.
- **Ack-superseded** (`ack-superseded`, C2): at ack execution the slot no
  longer holds the exact ingested payload (replacement fill present or
  already empty) — no clear occurs, the replacement is preserved, and a
  warning is logged. The C2 full-payload generation token and the writer
  quadruple are distinct; neither substitutes for the other.
- **Confirm corroborated** (`confirm ingested corroborated`; confirm corroborated): a confirm
  record matching a pending intent by the same quadruple
  `(w,k,g,r_reg)`, unexpired under the intent's original TTL and
  unconsumed, ingested before settle evaluation. Confirm never extends
  TTL, creates an episode, resets settle, or overwrites the snapshot.
- **Confirm-generation-rejected** (`confirm-generation-rejected`,
  ack-discarded, C3-GEN/CR10-N2/C3-GEN-ID/OQ-GCANON): a confirm that
  fails quadruple matching, with the reason named among stale (delayed
  confirm for expired/consumed/evicted predecessor A never corroborates
  reused-`(w,k)` live B), expired, **consumed**, wrong generation
  (`wrong-g`), wrong stamp (**stale-rr** / `wrong-rr`), and
  **non-canonical** `g`/`r_reg`/`rr` (malformed at ingestion, never
  integer-coerced into equality). The restored-counter remint rows are
  covered in both epochs: a stale `(g_A,r_A)` confirm against a reminted
  `g_B==g_A` at later `r_B` is stale-generation/stale-stamp rejected,
  and consumed-window confirms (CR11-N1, §4) are rejected the same way.
  The writer is uncorroborated fail-safe; legacy confirms missing `g` or
  `rr`, or non-canonical in either, are malformed ack-discard.
- **Duplicate-generation-rejected** (`duplicate-generation-rejected`):
  the extended mint scan rejects a candidate generation, detectably,
  writer unregistered, seq increment consumed as a gap, sampled canonical
  mint epoch E discarded, pair byte-unchanged. Two sources, both at the
  run's single canonical mint epoch E (sampled once at run start before
  dedup and seq persistence, T1 §8): **M1 slots** — candidate `g` equals
  the `g` of any slot-standing record (intent or confirm); **M2
  pair-maxg-or-clock-regression** — E == recorded epoch with candidate
  `g <= recorded maxg`, or E < recorded epoch (clock regression; `E==0`
  likewise rejects and never writes `0:<g>`). This includes the
  **same-second r_B==r_A** branch: an exact `(w,k,g,r_reg)` repeat
  necessarily has candidate E == predecessor `r_reg` (`r_B==r_A`) and is
  rejected by same-epoch M2 — no same-second exception remains
  (C3-GEN-ID). E != predecessor epoch yields a different `r_reg`
  distinguished by quadruple corroboration instead.
- **Generation-highwater-rejected** (`generation-highwater-rejected`):
  parse/write rejects at mint and at confirm parse-check, including
  unparseable/non-canonical pair content and pair write/read-back
  failure; the mint is rejected, no fill, no highwater change. The
  iff-grammar rejects belong here at mint/confirm parse time and at
  probe time (§4): canonical pair grammar is `epoch>0 iff maxg>0`, so
  `0:5` and `5:0` are iff violations (CR13-N1). **No overflow-by-count event
  exists** (no overflow-by-count event) in r13/r14: the pair is ≤21 chars at any writer/mint count,
  count-independent, so there is no overflow-by-count rejection path to
  log (CR12-N1).
- **Generation-seq-write-failed** (`generation-seq-write-failed`,
  CR12-N3): seq write/read-back failure inside a mint run rejects that
  mint detectably — writer unregistered, no fill landing on the failure,
  no pass/`(g,r_reg)` returned, no highwater update — and the sampled
  canonical epoch E is discarded (the E-discard path; every retry is a
  new serial run taking a fresh E sample, never a guessed pass).
- Ingestion lifecycle events completing the set: consumed (once, atomic
  in one guard event), expired, expired startup ack-discard
  (`ack-discard` warning, not ingested), duplicate startup
  (duplicate-suppressed against the persisted snapshot `(k,r)`),
  ineligible intervening, malformed ack-discard (non-canonical fields,
  schema/limit failures), oversize/overflow reject, safety eviction,
  expired-unswept victim eviction (CR10-N1).

## 4. Registration, dedup, orphan, probe and read-back events (AC17)

- **Register dedup-domain** (CR10-N1): the dedup scan considers only
  eligible targets — unexpired, still-standing intent records (`cf`
  absent) at canonical epoch E, matched by `k`, first wins, returning the
  live stamp. Confirm records and expired-unswept intents are never
  dedup targets; their stale `(g,r)` is never returned as a pass (a
  confirm-occupied slot mints fresh B returning `(g_B,r_B)` != the stale
  confirm stamp). Dedup-hit discards E.
- **Dedup consumed-window** (`register dedup consumed-window`, CR11-N1):
  a guard-consumed intent whose ack-clear has not yet executed still
  dedup-matches by `k` and returns the consumed stamp as a pass —
  logged as this warning. The window closes at the earliest of ack-clear
  execution, slot eviction/replacement, or intent expiry; the complying
  writer's write lands unattributed and its consumed confirm is rejected
  (false-hold only, never a second corroboration, T1/T5 §6).
- **Orphan confirm: buffered / applied / discarded-at-TTL**
  (`orphan confirm buffered`, applied on later quadruple-matching intent
  ingestion while unexpired, `orphan-discarded` warning at intent expiry
  or confirm-stamp+TTL sweep): orphan buffering keyed `(w,k,g,r_reg)`;
  an orphan for `(g_A,r_A)` never applies to `(g_B,r_B)`. The
  discarded-at-TTL event is the orphan-discarded-at-TTL warning.
- **Overflow/eviction**: overflow reject (all slots full; comfort
  rejected unregistered, safety evicts smallest-`r` comfort at fill-run
  execution or is rejected if none), safety eviction, and
  expired-unswept victim eviction are each logged; dropped queued runs
  (register/confirm/ack) surface through their fail-safe outcomes
  (unregistered / uncorroborated / periodic re-ack), never as passes.
- **Read-back mismatch** family (CR3-N1): slot fill read-back failed,
  confirm read-back failed (uncorroborated), snapshot read-back
  failed/unverified (intent kept in the mirror, retry next guard event,
  ack request still proceeds). Exact-compare read-back inside the same
  serial run; pass iff the exact payload (or, for ack/seq/highwater,
  the exact target content) is present.
- **Probe events** (startup probe, per item: started, pass/fail per
  item including length/canonical/highwater checks and the normalization
  outcome; helper missing named as config error):
  - `generation-highwater-unparseable` probe error — present and
    readable but not exactly one canonical `epoch:maxg` pair satisfying
    the iff grammar, or over its 255 bound. Probe rows asserted:
    **empty / 0:0 zero-history probe pass** (no event, no probe write to
    this helper, CR12-N2); **`0:5` reject** and **`5:0` reject**
    (iff violations are `generation-highwater-unparseable` errors);
    **`5:1` pass**. Highwater-unparseable also rejects mints/confirms
    fail-closed until the defined operator reset (§3,
    `generation-highwater-rejected`).
  - `generation-exhausted` probe error: generation-seq at `9999999999`
    is named exhausted, mints rejected no-wrap (CR10-N2).
  - `generation-seq-normalized`: a leading-zero generation-seq is
    normalized at startup probe by one pre-baseline script probe-mode
    invocation (sole stated normalization exception, OQ-GCANON); log
    digit counts only. Unparseable/missing/over-10-digit seq is a named
    config error with register fills rejected until fixed.
  - Probe length error: helpers mandated `min=0/max=255` (slots,
    snapshot, probe, highwater — CR3-N1); a non-conforming length
    provisioning (e.g. default `max=100` silently dropping over-length
    payloads) is the named probe length error, and fill/snapshot
    read-back detects the drop as a visible failure rather than a pass.
  - Datetime shape (date+time mandated; time/date-only is a probe
    config error, degraded) and per-domain safety/occupancy/demand
    mapping errors (probe config error treated active / probe-disabled,
    never cancelling) are probe-level errors.
- Helper write failure: error log naming the helper, mirror
  authoritative, retry on each subsequent guard event until success or
  superseded by release; a failed commit still protects in memory
  (= tentative instant).

## 5. Lifecycle events: release, recalc, periodic, safety (AC17, AC8)

- **Release/coalescing**: release obligation created per obligation
  (exactly four release events, T2 §4), coalesced into one persisted
  `recalc-pending` with the logged count incremented per obligation;
  released entered after a successful discharge with no episode open and
  no committed deadline standing; pending retained on failure with
  retry scheduled (60 s, configurable min 10 s; error per failure,
  success log on recovery).
- **Expiry/supersede**: expiry-during-episode obligation (CR3-N4 —
  committed consumed, episode not cancelled, discharge deferred while
  the episode stands) and `expiry obligation superseded-by-commit`
  (`superseded-by-new-commit`): logged, coalesced count audit-retained,
  no discharge under the new hold, no protection-ended because derived
  active never fell.
- **Recalc correlation family** (CR2-N7, T2 §7): recalc issued with its
  correlation id (`r` + epoch ms + attempt sequence, persisted in
  flight) plus reason codes and coalesced count; result ok consumed;
  result error; timeout (default 30 s, configurable 10–300 s) fails the
  attempt and a late result is stale; stale result ack-cleared, warned,
  ignored. **Result-open-episode** (result-open-episode; `result-ok consumed episode-open`,
  released-deferred): a matched ok arriving while an episode is open
  closes the discharge (correlation cleared, obligation satisfied) but
  never enters `released` and never touches the episode. Startup join:
  a persisted matching result is consumed first (no new call); an
  in-flight attempt with no result counts as failed and is retried.
  Missing `recalc_action` is a probe error; obligations stay pending.
  Results are repeat-safe — no exactly-once claim across crashes.
- **Periodic recovery events** (CR3-N2, default 60 s): periodic
  re-evaluation re-reads the safety predicate, occupancy, the
  persisted-until-consumed release-request, deadlines and
  `recalc-pending`, and — per tick — baseline re-diff (armed/joined,
  recovery-restart under C1 precedence with last-edit unchanged on an
  `== L` return; later duplicate ticks never re-reset settle), slot-scan
  (ingested / discarded / re-ack-requested: a dropped ack run is
  recovered by re-requesting ack of the still-standing payload), orphan sweep
  (orphan sweep; discard at TTL), and the empty-slot bound seen event (C2:
  scan empty is a no-op bound, never reconstruction). Backlog coalesced:
  pending climate diffs coalesce into the current episode fail-safe,
  error logged, no never-dropped claim beyond the queue bound.
- **Safety family**: deferred safety with cause (the earliest
  active-or-unknown configured entry is the logged deferral cause and
  tie-break; unknown = active, permanently unknown = indefinite visible
  pending + error per retry), safety bypass, safety-subset stripped
  (§2), and vacancy cancelled (incl. `provisional+held` as one
  obligation) with vacancy-suppressed edits logged while off.
- **Protection-ended / startup-release**: protection-ended fires exactly
  once per protection-end event, including startup-release (startup
  reconciliation consuming an expired committed deadline or a restarted
  provisional past its derived instant, even though already inactive);
  it carries time, reason (incl. `startup-release`), and a unique id.
  Extended commit (post-restart unattributed commit of a restarted
  provisional, missing/corrupt last-edit falling back to baseline
  time + hold with an error log) is logged at its own point.
- Recirculation visibility (brief, T4 owns the boundary): demand
  changed, recirc issued (including renewals), duplicate suppressed,
  paused under hold, disabled demand treated unknown (CR3-N6), and
  reconciled at protection-ended / startup. Every issuance/suppression
  is logged; request values are logged as values, never setpoints.

## 6. Severities and justified exceptions (AC17 / spec §7)

The severities mapping (severities) contracts which records are info, warning, and error;
visibility is through the logbook/logs, with no new alerting surface.

- **Info**: ordinary lifecycle — provisional armed, committed settle,
  intent ingested, consumed, coalesced, released entered,
  protection-ended, recalc issued/ok, periodic recovery, reconciled,
  demand changed, recirc issued/duplicate suppressed/paused.
- **Warning**: unattributed commit, corroborated stand-down,
  uncorroborated-match retained, confirm-generation-rejected,
  duplicate-generation-rejected, generation-highwater-rejected,
  register dedup consumed-window, orphan discarded (incl.
  discarded-at-TTL), expiry/ineligible/late/snapshot-diagnostic,
  startup ack-discards and duplicate startup, overflow reject/evict,
  ack-superseded, malformed ack-discard, stale result discarded,
  retry scheduled/failed, read-back mismatch (slot/snapshot), vacancy
  cancelled, extended commit.
- **Error**: probe/helper/length/datetime/canonical/highwater config
  errors (incl. `generation-exhausted`,
  `generation-highwater-unparseable`, iff-grammar rejects), `generation-
  seq-write-failed`, `generation-seq-normalized` outcome failures,
  helper missing/write failed, slot/snapshot/confirm read-back failures,
  calc error/timeout/service failures, permanent pending retries
  (indefinite safety deferral), backlog coalesced overflow handling, and
  seq/highwater write failures inside a mint run. Write failures retry
  per §4 with the mirror authoritative; error per retry, success log on
  recovery.

Justified exceptions (spec §7, each recorded, none silently dropped):

- **Loki**: labels are service+level only; instance/entity/writer/key/
  correlation fields are never labels. Existing pipeline retention and
  ingestion are unchanged; the loss consequence is that the guard
  continues fail-safe on helper/mirror state with derived sensors as
  local truth. Exception: no pipeline change (deployment excluded, R16).
- **Prometheus**: justified exception — no metrics/scraping. Reason: a
  blueprint has no scrape surface, and recorder history is the
  operational record. Consequence: no Prometheus alerting until a future
  implementation chooses counters; visibility is logbook/logs (AC17).
- **Tracing/health**: justified exception — no tracing in a
  single-process blueprint. Correlation is instance+correlation+event;
  readiness is baseline/probe visible sensors plus error logs.
  Consequence: causality is reconstructed from fields, not traces.
- **Operations**: no dashboard/alert (deployment exclusion). This
  fragment specifies the contract now; a future implementation must
  verify JSON log capture, delivery into the existing store, and failure
  visibility in the HA harness pre-live (recorded deferral, AC17). Log
  shipping loss degrades visibility only — the guard continues fail-safe
  on its persisted helpers/mirror.

All events above degrade fail-safe (unattributed-armed, never
falsely-policy) when evidence is missing, and nothing here claims the
events have been observed on a live instance.
