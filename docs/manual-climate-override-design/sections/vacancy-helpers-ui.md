# Vacancy, helpers and UI provisioning — non-normative exposition

> Scope and status. This fragment is non-normative exposition only. It
> restates, in explanatory form, planner-owned semantics in the canonical
> spec `manual-climate-override` revision r14, design sections
> "Vacancy", "Helpers, UI, last-edit" and "Helper failure, probe,
> dispatcher" (probe and helper-failure parts), task T3 and acceptance
> AC7, AC9 (ticket 01). It originates no semantics, widens none, and
> contradicts none; where wording here and the spec differ, the spec
> governs. The operator-reset precondition in §5 reproduces the design
> clause in full — recording the epoch+TTL horizon, every-slot fallback,
> and the no-live-intent / no-buffered-orphan condition — because that
design clause governs over the narrower AC9 summary wording. Material
on classification, registration minting and lifecycle/release in the
> T1 and T2 fragments are cited here only where vacancy or helpers join
> them. This fragment describes no implementation, no deployment, no
> live inventory and makes no physical-device or runtime proof claim
> (R16 / AC16); the research note remains unverified input only. All
> terms below are spec terms cited by their anchors.

## 1. Vacancy domain table and explicit-off semantics (CR-M2/L1, CR2-N10; AC7)

Vacancy cancellation is optional and disabled by default: unconfigured
occupancy means no vacancy behaviour at all. When one occupancy entry
is configured, it carries an `entity_id` plus the literal domain
mapping below — explicit off is a domain-mapped state, never inferred
from absence of a state:

| Occupancy domain | Explicit off (cancels) | Explicit on (present) |
|---|---|---|
| `binary_sensor` | `off` | `on` |
| `person` | `not_home` | `home` |
| `device_tracker` | `not_home` | `home` |
| `switch` | `off` | `on` |
| `input_boolean` | `off` | `on` |
| any other domain | only explicit configured on/off literals | the configured on literal |

An other-domain entry without explicit on/off literals is a
probe-disabled error and never cancels: the domain table's fallback is
"other domains need explicit on/off literals else probe-disabled error
never cancels" (AC7). Explicit off cancels provisional protection
(tentative discarded, settle stopped, episode eligibility void,
attribution `none`) and held protection (committed deadline consumed);
cancelling both at once (`provisional+held`, T2 §2–3) is exactly one
release obligation, not two. While off with no protection standing,
explicit off suppresses arming and creates no obligation and no
calculation. Unknown or unavailable occupancy neither cancels nor
suppresses: a provisional episode settles normally and a held deadline
stands. Return from off never reactivates a cancelled hold — "Return
never resurrects consumed deadline": the next qualifying edit after
return starts a fresh episode against the resynced baseline (§2), it
does not revive the consumed tentative or committed instant.

## 2. Suppression and per-attribute resync incl. avail/L (CR2-N10, C1; AC7)

While occupancy is explicitly off, qualifying edits update last-edit
(§4), are logged `vacancy-suppressed`, create no episode and no
tentative deadline, and silently resync the baseline per attribute to
the current valid values. Resync is per-attribute and uses the same
`(B, L, avail)` bookkeeping as T1 §3, so the suppressed interval leaves
no residue that could later masquerade as a diff:

- Valid current value: `B = L = current`, `avail=true` for that
  attribute — valid resync sets `L=avail=true` per attribute
  (`avail=false` is never left standing for a resynced valid value).
- Current value `None`: prior `B`/`L` are kept and `avail=false`
  stands — a `None` during suppression neither resyncs nor clears the
  retained last valid value (§1's "`None` keeps prior B/L/avail=false").
- A suppressed value observed again after return is therefore no diff
  (`== B` after resync): no new candidate episode, and no trajectory
  contamination, because the suppressed observations never entered an
  episode's diff set or observation history in the first place.

Unknown/unavailable occupancy performs no resync and no suppression
(§1): edits diff against the pre-off baseline exactly as if vacancy
were unconfigured. The asymmetry mirrors safety (T2 §5): unknown
safety is fail-safe active, unknown occupancy is neutral.

## 3. Helper and script list: shapes, lengths, sole writers (CR-L3, CR2-N1/N11, CR3-N1; AC9)

The companion YAML helper package, per configured prefix, and the
equivalent UI provisioning (§6) provide the same names, types and
defaults. There is exactly one authoritative committed deadline
(`hold-until`) and no duplicate editable hold flag — derived
hold-active is a sensor computed from episode-open-or-committed-future
(T2 §1), and no `input_boolean` hold flag exists.

| Helper (per prefix) | Type / shape | Initial / sentinel | Sole writer |
|---|---|---|---|
| `hold-until` | `input_datetime`, date+time | cleared = `1970-01-01T00:00:00` exactly | guard (commit/release/startup only, T2 §1) |
| `last-edit` | `input_datetime`, date+time | epoch = never-edited only (§4) | guard |
| `attribution` | `input_text` | `none` …, incl. `attribution-pending` and `*-intent-matched-corroborated` labels (T1 §5) | guard |
| `guard-state` | `input_text` | protection token + discharge token (§4) | guard |
| `commanded-snapshot` | `input_text`, `min=0/max=255` | empty | guard (read-back checked, T1 §7) |
| `intent-slot-1..8` | `input_text`, `min=0/max=255` | empty | register script only (script sole-writer, §5) |
| `generation-seq` | `input_text`, decimal counter | `0` canonical (§5) | register script only |
| `generation-highwater` | `input_text`, `min=0/max=255` | empty = zero-history (§5) | register script only, at fresh mints |
| `release-request` | `input_boolean` | off; press stays on till consumed (T2 §4) | manual producer sets, guard resets off |
| `recalc-result` | `input_text` | empty | policy sole writer, guard sole clearer (T2 §7) |
| `probe` | `input_text`, `min=0/max=255` | empty | guard, probe-time only (§5) |
| `recirc-last-request` | `input_text` | `none` pre-first | guard/recirculation issuance (T4) |

Derived, not stored: hold-active sensor, plus sensors for committed
deadline, tentative-or-committed effective deadline, last edit and
last attribution. Occupancy and safety entities are referenced, not
owned, by this package. Length provisioning (CR3-N1): slots,
commanded-snapshot, probe and generation-highwater are mandated
`min=0/max=255` in YAML, in the UI instructions and in the
name-and-default table (a row per slot plus snapshot, probe and
highwater, each stating `min=0/max=255`); the platform default
`max=100` is non-conforming because over-length content is silently
dropped with no exception. Payload budgets that fit inside 255 are
the T1 fragment's subject (intent ≈174 chars field-present, snapshot
≈181, confirm ≈137, all under the 200 script cap).

The queued register script (queued mode, `max_runs` 8, aligned with
the 8 slots; ack/confirm runs share the same serial queue, T2 §8)
exposes four modes on one script entity: register, confirm, ack and
probe. Probe mode additionally performs the generation-seq
normalization of §5 — probe-normalize is the same probe mode invoked
pre-baseline, not a fifth mode. All slot mutations, generation-seq
writes and generation-highwater writes occur only inside script runs
(T1 §7–8); confirm and ack runs never write either generation helper.

## 4. Datetime, epoch sentinel, last-edit, visible state (CR2-N11, CR-L3; AC9)

Both `input_datetime` helpers mandate date+time; a time-only or
date-only shape is a probe config error and the item is degraded
(§5). The cleared `hold-until` is exactly `1970-01-01T00:00:00`,
treated as cleared under the state gates: startup release fires only
from `held`/`provisional+held`/`recalc-pending`/expired restarted
provisional, never from a bare epoch `idle`/`released` (T2 §1, §4).
Epoch service acceptance is a limitations-register spike: if the
epoch value is rejected at runtime, the mirror-and-retry rule (§5)
covers it; the mandated representation does not change. Last-edit
epoch means never-edited initial only — once written after an edit,
last-edit is never cleared and has no cleared sentinel after edit.

Last-edit is the observation time of the latest qualifying candidate
diff (the change that starts an episode or resets settle; a
periodic-discovered unseen change only — a re-observed
already-represented diff never updates last-edit or resets settle,
CR7-N1), plus vacancy-suppressed qualifying edits (§2, logged). C1
exception: a diff-set `None`→valid recovery with returned `== L`
restarts the settle timer but is NOT a new candidate observation —
last-edit and attribution candidate unchanged, recovery precedence
applying to settle only, never to last-edit; returned `!= L` is an
unseen candidate with last-edit = observation time (T1 §3). Fan-mode
and current-temperature observations never write last-edit. Last-edit
is written at provisional start, pre-verdict, and retained after
settle, stand-down and release; it derives the tentative instant only
while provisional and is display-only otherwise.

Visible state (R9/AC9): `attribution` carries the settled label incl.
`attribution-pending` while provisional and the
`*-intent-matched-corroborated` labels on corroborated stand-down
(T1 §5). `guard-state` encodes the protection token
(`idle`/`provisional`/`held`/`provisional+held`/`released`) separately
from the discharge token (`none`/`recalc-pending` + coalesced count +
correlation, T2 §2), so `released` and pending-with-count are visible
independently. Manual release is the `release-request` input_boolean:
the producer leaves the press on till the guard consumes the edge,
clears any deadline, and resets the helper off (T2 §4).

## 5. Probe discipline, generation helpers, operator reset, helper failure (CR2-N4, CR3-N1, CR12-N1/N2/N3, CR13-N1, OQ-GCANON; AC9)

### Startup probe — non-destructive, one stated exception (CR2-N4)

The startup probe is non-destructive and pre-baseline: (a) reads and
checks presence/readability of all required helpers — the slots,
`generation-seq`, `generation-highwater`, `recalc-result`,
`recirc-last-request`, the register script (all modes exist),
`recalc_action`, datetime shapes and `min=0/max=255` provisioning of
slots/snapshot/probe/highwater where checkable; (b) proves the write
path only on the probe helper: write a >100-char nonce (>100 probe
nonce), exact read-back, clear — the >100 length is what exposes a
non-conforming `max=100` helper whose silent truncation a short probe
would miss (CR3-N1), and the probe helper is the sole guard
probe-time write; (c) register ping: the probe flag validates script
existence and writes no slot/intent (ack-mode probe with a bogus
slot/payload no-ops `ack-superseded` by design if ever exercised;
ping preferred); (d) generation-seq canonicalization, the sole stated
exception below. Missing/unreadable/probe/script-ping/datetime/length
items are error-logged by name and set the degraded flag (§5,
helper-failure). Forbidden at probe time: any guard write — including
same-value writes — to hold-until, last-edit, slots, snapshot,
generation-seq, generation-highwater, guard-state, attribution,
release-request, recalc-result or recirc-last-request (side-effect
events); slot writes and both generation helpers are written only via
register-script modes, and the guard never writes seq/highwater in
any mode. Script sole-writer rows therefore read: guard writes none
of slots/generation-seq/generation-highwater, ever; writers never
write them either; the register script is the sole writer of all
three, and of generation-seq normalization in probe mode.

### generation-seq: 10-digit counter, exhaustion, normalization (CR12-N3, OQ-GCANON)

`generation-seq` is a register-script-owned decimal counter,
1–10 digits canonical after startup normalization, sole writer the
register script; it is not a slot and carries no payload. Probe
checks it readable and parseable as decimal ≤10 digits, all-digit:
missing/unparseable is a named config error with register fills
rejected until fixed; writes/read-backs in a mint run are exact
canonical comparisons, never integer-coerced. Exhaustion: at
`9999999999` the probe names `generation-exhausted` (generation-seq
exhausted-at-9999999999, probe-named) and mints are rejected no-wrap —
the counter never wraps to 0 and never mints a duplicate `g`.
Normalization (script probe-mode, canonical read-back, no-mint): if
the provisioned value is all-digit ≤10 digits with leading zeros
(length >1, first char `0`), the guard probe invokes register-script
probe mode exactly once pre-baseline, before any mint this startup;
the script (sole seq writer, inside its serial run) strips leading
zeros (all-zero → `0`), writes the canonical form, read-backs exact
and logs `generation-seq-normalized` (digit counts only, never
payload values). Already-canonical entails no write. A normalization
write/read-back failure, or a post-normalize non-canonical read, is a
named config error/degraded with fills rejected — never mint from a
non-canonical seq. This script-executed normalization is the sole
probe-time write to a protected helper, pre-baseline and pre-mint by
construction; the guard itself still writes nothing.

Seq-failure mint rejection (CR12-N3): a generation-seq write/read-back
failure inside a mint run rejects that mint detectably —
`generation-seq-write-failed`, writer unregistered, the sampled
canonical epoch `E` discarded (T1 §8), no fill/pass and no
highwater update, never a guessed pass, and no fill lands on a seq
persistence failure. The seq increment is persisted and read back
before the slot scan/fill within the same serial run, so a failed
persistence cannot leave a fill carrying an unpersisted `g`.

### generation-highwater: pair grammar, iff rows, defined operator reset (CR12-N1/N2, CR13-N1)

`generation-highwater` is a register-script-owned `input_text`
(`min=0/max=255`, worst case 21 chars) holding exactly one canonical
pair `<epoch>:<maxg>` — single colon, no spaces/labels, each field
canonical decimal ≤10 digits; sole writer the register script at
fresh mints only (confirm and ack runs never write it; guard and
writers never write it); it is not a slot and carries no expected
values. Canonical pair grammar (CR13-N1): `epoch>0 iff maxg>0`. The
only zero-history values are the EMPTY string, logically (0,0), and
the canonical sentinel pair `0:0`; fresh helpers start empty. Probe
rows asserted (AC9/T3): empty pass; `0:0` pass (zero-history — probe
passes with no probe write to this helper, and the first fresh mint
writes the canonical pair); `0:5` reject
`generation-highwater-unparseable` (0:5 iff row); `5:0` reject
`generation-highwater-unparseable` (5:0 iff row); `5:1` pass (5:1 iff
row). Any other non-empty unparseable/non-canonical/over-bound
(>255)/iff-violating content — incl. `0:<maxg>=1` and
`<epoch>=1:0` spellings — is the named
`generation-highwater-unparseable` config error with register/confirm
fills rejected until fixed by the defined operator reset below,
never coerced into a pass that would silently disable the M2
same-second guard (T1 §8). The pair is never pruned or expired by any
actor; fresh mints overwrite it only with epoch (canonical `E`) ≥
recorded epoch, so a clock regression below the recorded epoch fails
registration closed (T2 §7).

Defined operator reset — design clause reproduced in full: set the
helper to the empty string (preferred) or canonical `0:0` ONLY when
the script clock now is beyond recorded epoch + TTL (the epoch read
from the helper before clearing; when the damaged content has no
readable epoch, only when now exceeds every slot-standing r + TTL)
AND every prior identity is dead (all slots empty or expired-unswept,
no live pending intent or buffered orphan within TTL at reset). The
reset deliberately surrenders same-second M2 history, so the horizon
precondition is what keeps a post-reset mint from exactly repeating a
still-actionable predecessor (post-reset mints carry a fresh canonical
epoch `E` > every pre-reset `r_reg`); guard/writers never perform
this reset write — it is an operator action on the helper, after
which probe re-validates the empty/`0:0` zero-history pass. This
full design precondition (recorded-epoch+TTL horizon, slots
empty/expired, no-readable-epoch fallback: every slot-standing
`r` + TTL, and no live pending intent or buffered orphan within TTL)
governs over AC9's narrower summary ("only when now exceeds recorded
epoch+TTL with all slots empty/expired").

### Helper failure and degraded mirror (CR-M5)

Any helper write failure: error log naming the helper, the in-memory
mirror is authoritative, and the write is retried on each subsequent
guard event till success or superseded by release. A failed commit
still protects in memory at the tentative instant; a failed
release-consumption leaves state `released`-or-pending with no
duplicate discharge this run, reattempted next event/periodic. Slot
fill or snapshot read-back mismatch is this same write-failure
variant (T1 §7). A generation-highwater pair write/read-back failure
inside a mint run rejects that mint detectably
(`generation-highwater-rejected`, writer unregistered, no fill/pass),
never a guessed pass. Degraded probe state is fail-closed: the mirror
(committed deadline else none, last-edit else none, guard state,
pending obligation, episode state, per-attribute `B`/`L`/`avail`) is
authoritative; protection stands in memory, suppression follows the
mirror, and the restarted missing-last-edit rule applies (T2 §1).
When the registration medium itself is unavailable, registration is
impossible (writers unregistered/uncorroborated), the guard re-probes
read-only per event, and discharges pending obligations when the
medium returns. Helper failure never blocks
classification/provisional/vacancy/safety — protection degrades to
the mirror, never to unprotected.

## 6. YAML/UI equivalence by name-and-default table (CR-L3, CR3-N1; AC9)

One name-and-default table governs both provisioning paths: YAML
package and UI instructions state identical names, types, shapes,
initials and defaults, including date+time on both datetime helpers
and `min=0/max=255` on slots, snapshot, probe and highwater. The
generation-seq row states: `input_text` decimal counter, initial `0`
canonical, 1–10 digits, sole writer the register script, exhaustion
at `9999999999` rejected no-wrap (§5). The generation-highwater row
states: `input_text` `min=0/max=255`, initial empty = valid
zero-history, probe passes with no write to it, first fresh mint
writes the canonical pair, pair grammar `epoch>0 iff maxg>0` stated
in the row, worst case 21 chars, sole writer the register script at
fresh mints only (§5). Script rows state the queued register script
(`max_runs` 8) with probe/register/confirm/ack modes — probe mode
including the exactly-once seq normalization — equivalently
provisioned with the 8 slot helpers; read-back rows state slot fill,
snapshot and seq/highwater write+exact-read-back verification
(§5, T1 §7). Equivalence is by this table: same names/defaults on
both paths, one committed deadline, no duplicate editable hold flag,
derived hold-active as the only hold-activity signal.
