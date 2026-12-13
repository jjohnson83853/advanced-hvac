# Recirculation — non-normative exposition

> Scope and status. This fragment is non-normative exposition only. It
> restates, in explanatory form, planner-owned semantics in the canonical
> spec `manual-climate-override` revision r14, design section
> "Recirculation (CR-H6, CR2-N6, CR3-N6)", and acceptance AC10, AC11,
> AC12, AC13 (ticket 01, R10–R13), continuing T1
> `classification-and-registration.md` and T2
> `lifecycle-release-safety.md`. It originates no semantics, widens none,
> and contradicts none; where wording here and the spec differ, the spec
> governs. It describes no implementation, no deployment, no live
> inventory and makes no physical-device or runtime proof claim
> (R16 / AC16). OT10 named below is a future planned scenario, not an
> executed result. The superseded duty-cycle and live-controller
> readings from unverified research input are not used anywhere here:
> 60 and 0 are request values (section 4), never durations of an
> on/off cycle the guard interprets.

## 1. Separable boundary and the request surface (AC10, AC13)

Recirculation is a separable module sharing exactly two things with
the hold guard: the derived `hold-active` signal and the
`protection-ended` signal (section 7). It is not a setpoint path: it
never writes the climate entity, the committed hold deadline, or any
classification input, and hold classification never reads recirculation
state back. That separation is the boundary the spec names
"separable recirculation" (R10).

**Demand inputs.** Each demand entry is a configured entity plus an
on-state mapping (`entity` + `on_state`). Defaults: `binary_sensor`,
`switch` and `fan` entries treat `on` as the on-state. Any other
domain needs an explicit `on_state`, else the entry is probe-disabled
with a probe error. The explicit off-state for a domain is the
complement of its on-state, and only an explicit off-state counts
toward confirmed all-off (section 3).

**Disabled entries count as unknown (CR3-N6).** A disabled demand
entry is unknown for every demand predicate: it is never known-on,
never explicit-off, it cancels a pending all-off confirmation exactly
like an unknown entry, and it never confirms all-off. If every entry
is disabled or unknown, all-off is therefore never confirmed. This is
the mirror image of the safety predicate (T2): there, unknown blocks
discharge; here, unknown/disabled blocks only the all-off
confirmation, never a known-on issuance and never retention
(section 5).

**Action targets.** Each target entry is the entire request surface:

| Field | Requirement |
|---|---|
| target entity | required |
| action (`domain.service` or script entity) | required |
| `request_parameter` | required — one numeric parameter receiving the request minutes |
| `static_parameters` | optional, passed verbatim |
| `fan_only_safe` | bool, default `false` (section 6) |

Issuance calls the action with the static parameters overridden by
`request_parameter` = the request value (on-minutes or 0). A missing
required field makes that entry probe-disabled (probe-disabled entry
error); it issues nothing. The guard cannot inspect what an external
action ultimately writes (section 6).

**Runtime defaults and validation (AC13).** On-minutes default 60,
valid only when `>= 1`; a configured on-minutes `< 1` disables the
module with a startup error and issues nothing. Off default 0.
All-off debounce defaults to 60 s and is configurable (AD-3 in the
spec evidence).

## 2. OR demand, both-edge reevaluation, episode timer (AC10, AC13)

Demand is a logical OR across the selected demand entries: any single
known-on entry establishes confirmed demand. Demand is reevaluated on
both edges of every entry — an entry becoming known-on and an entry
leaving known-on (to explicit off, unknown, or disabled) each trigger
one reevaluation of the OR predicate — plus at startup, at timer
expiry, and once per `protection-ended` id (sections 5, 7, 8). No
edge is privileged: the all-off side is gated by debounce and the
disabled=unknown rule (section 3), the on side is not.

On confirmed demand the module issues the on request once:
`request_parameter` = configured on-minutes (default 60), and starts
the per-request episode timer for that many minutes. The timer
belongs to the current request episode; it is not a duty cycle — the
module issues a request value and lets the downstream action own the
duration it represents (section 4).

**Expiry outcomes.** When the episode timer expires, demand is
reevaluated once:

- **Expiry + confirmed demand:** renewal — re-issue the on request
  (same configured minutes) and restart the episode timer. Renewal
  while demand persists is continuous with-demand behaviour (AD-5),
  and each renewal re-issues by design even though the value equals
  the last issued value (dedup exemption, §4).
- **Expiry + unknown/disabled demand:** issue nothing, and mark the
  episode expired-unknown. The next known-on observation is a fresh
  issue: on request plus a restarted timer, not a renewal of the
  expired-unknown episode.
- **Expiry + confirmed all-off:** no renewal; the all-off path
  (section 3) governs, still subject to its debounce/dedup rules.

Expiry is a reevaluation trigger only; it never by itself issues the
0 request, and it never releases or otherwise touches hold state.

## 3. Confirmed all-off, debounce, and the 0 request (AC10, AC13)

**Confirmed all-off** is a strict predicate: every *enabled* entry is
in its explicit off-state **and** there is no disabled entry and no
unknown entry. Any known-on, unknown, or disabled entry defeats it.

The predicate must be **sustained for the all-off debounce** (default
60 s, configurable, AD-3) before anything is issued:

- Any known-on, unknown, or disabled observation during the debounce
  cancels the pending confirmation. The next all-known-off observation
  restarts the debounce from scratch; partial progress never carries
  across a cancellation.
- Only when the full debounce elapses with confirmed all-off
  continuously true does the module issue the off request:
  `request_parameter` = 0 (the configured off value, default 0),
  exactly once.
- While all-off persists after that issuance, nothing is reissued:
  no repeated 0 at debounce intervals, no repeated 0 at timer ticks,
  no 0 merely because the predicate is re-observed. A later confirmed
  demand followed by a later confirmed all-off is a new episode and
  may issue its own single 0 after its own debounce.

**0-semantics.** `0` in the request means stop now: it is a
downstream stop-now contract on the receiving action, issued once
and then stopped — not a duration, not a throttle instruction, and
not one half of an interpreted on/off duty cycle. A target action
that receives the request parameter but does not interpret 0 as
stop-now (a non-interpreting target) is non-conforming under this
contract; whether a given downstream action honours it is
unverifiable from the guard's side and is named in the limitations
register (T5), never claimed as proven here.

## 4. Dedup by last requested value, renewals exempt (AC10)

Every issuance is deduplicated against the last issued request value:
an issuance whose value equals the last issued value is suppressed
and logged as a suppression. The two renewal paths are the only
exemptions, and both re-issue `on` by design (noted here with their
sections so the dedup rule never reads as absolute):

1. **Episode renewal** (§2): timer expiry with confirmed demand
   re-issues the on value and restarts the timer, even though it
   equals the last issued value.
2. **Protection-ended known-on renewal** (§8): a known-on reevaluation
   once per protection-ended id issues on and renews the timer,
   exempt from last-value dedup — a persisted last request already
   equal to `on` does not suppress it.

The 0 path has no renewal exemption: confirmed all-off after debounce
issues 0 once (subject to dedup against a last issued 0), and
protection-ended confirmed all-off `0`-dedup is explicitly unchanged
(§8). Every issuance and every suppression is logged — suppression is
observable, never silent.

## 5. Persistence, unknown retention, plain startup (AC12, AC10)

**Persisted last request.** Every issuance writes `recirc-last-request`
(`on` / `off` / `none` before the first issuance). It survives
restart, like the committed deadline and the slots (T2 §persisted
list). It is the sole memory the unknown path retains: under unknown
or disabled-only demand the persisted value is kept unchanged, no
action call is made, no timer runs, and nothing is inferred about
actual downstream device state from the retained value.

**Startup reconciliation (plain startup).** At startup the module
reevaluates demand once, with the persisted value deciding duplicates:

- **Known-on:** the episode timer starts. The on request issues only
  if the persisted last request differs from `on`; if persisted `= on`
  it is a renew with no duplicate issuance, logged as reconciled.
  (Plain startup is *not* a protection-ended renewal — the dedup
  exemption in §4 does not apply here; the startup-release path in §8
  is the exempt one.)
- **Confirmed all-off:** the debounce runs; the 0 request issues after
  it only unless persisted `= off` already.
- **Unknown/disabled-only:** retain the persisted last request (or
  `none`), issue nothing, start no timer, until a known-on
  observation establishes demand (§2). A disabled-only configuration
  behaves exactly like unknown-only here (CR3-N6 retention).
- **No remembered request (`none`) + no known-on:** nothing is issued
  — there is no remembered setting to retain and no command to send.

This is AC12's observable core: unknown/disabled demand produces zero
action calls and an unchanged persisted `recirc-last-request`; known-on
establishes demand; plain startup with persisted `on` starts the timer
with no duplicate issuance.

## 6. Hold interaction: pause and fan-only-safe (AC11)

While hold protection stands (provisional or committed — the derived
`hold-active` signal the module shares, §1):

- **Non-fan-only-safe targets pause.** No issuance (neither on nor 0),
  no renewal, and the episode timer is paused: it neither fires nor
  extends while paused. The last requested value is retained
  unchanged (persisted `recirc-last-request` untouched), so the
  post-hold reconciliation in §8 starts from the pre-hold request,
  not from an assumption.
- **Explicitly fan-only-safe targets may continue.** A target declared
  `fan_only_safe = true` (the contract is: the action writes
  `fan_mode` only) follows the normal rules of §2–§4 during a hold —
  confirmed demand issues, renewal re-issues, confirmed all-off
  debounces and issues its single 0, dedup applies as usual. The
  declaration is the operator's contract statement; the guard cannot
  inspect the external action's body, so a misdeclared fan-only-safe
  action that in fact writes setpoints is an unverified risk named in
  the limitations register (T5), not a guard-detectable fault and
  never a silent pass.

Pause ends exactly when protection ends, which is the single
transition that emits `protection-ended` (§8); the reconciliation
there is how a paused module resumes, once per id.

## 7. Protection-ended: the once-per-event signal (AC11, AC10)

Hold-active falling is a discrete event, not a level. The guard emits
exactly one `protection-ended` signal per protection-end event,
carrying the event time, a reason code, and a unique id. The signal
fires on exactly two event kinds:

**(a) Hold-active true-to-false.** Derived active goes from true to
false, by any of: a corroborated rule-1 stand-down (T1 §5); a
corroborated rule-0 safety-only discard leaving no remainder; or
release consumption of the protection (manual release, vacancy
cancellation, committed expiry — T2's four release events), including
the CR3-N4 composite case where a committed deadline expired during an
open episode, was consumed and its discharge deferred, and the episode
then stands down corroborated with nothing committed standing: the
true-to-false edge is that stand-down, and it emits the signal once.
(A settle that *commits* a new deadline as the episode closes is not a
false edge — active never fell — and emits nothing; T2 §CR3-N4.)

**(b) Startup-release.** Startup reconciliation consumes an expired
committed deadline (while held / provisional+held / recalc-pending) or
an expired restarted provisional episode (T2 release event 4), and
emits `protection-ended` with reason `startup-release` — even though
hold-active was already false at startup and no in-run true-to-false
edge occurred. The reason code is how the module distinguishes this
from a plain startup (§5).

**Never emitted** by: a safety predicate clearing on its own (safety
clearing defers no recirc signal and triggers no recirc reevaluation);
a baseline (re)establishment or reconnect resync; a plain startup with
no expired protection to consume; a schedule boundary (which never
releases holds either, T2). A safety-deferred discharge does not delay
the signal: protection has ended when hold-active falls, regardless of
whether the recalc discharge is still pending behind safety (T2 §4).

**Once per id.** The module reevaluates demand once per signal id.
A redelivery of the same id (duplicate queued event, restart replay of
a persisted in-flight signal) is suppressed: no second reevaluation,
no second issuance, no second renewal. A *new* protection-end event
carries a *new* id and reconciles again, once.

## 8. Protection-ended and startup reconciliation in the module (AC11, AC12, AC10)

On each fresh protection-ended id the module reevaluates demand
exactly once, per the current predicate at that moment:

- **Known-on:** issue `on` and renew (restart) the episode timer,
  **exempt from last-value dedup** — a persisted last request already
  equal to `on` does not suppress this issuance (§4 exemption 2).
  This is the "startup-release exemption" in its general form: the
  startup-release variant (§5 contrast) renews exactly once even with
  a persisted 60/`on`. The issuance and timer are also the resume
  point after a §6 hold pause.
- **Confirmed all-off:** start the all-off debounce (§3); if it
  completes uninterrupted, issue 0 subject to unchanged dedup — a
  persisted last request already `off` suppresses it, logged. The
  protection-ended edge does not waive the debounce and does not waive
  0-dedup.
- **Unknown/disabled:** retain `recirc-last-request`, issue nothing,
  start no timer — the §5 unknown-retention rule, unchanged by the
  signal. Unknown retention is never overridden by a signal; only a
  later known-on establishes demand.

Non-fan-only-safe targets paused during the hold reconcile here (and
only here); fan-only-safe targets that continued during the hold are
still reevaluated once per id — for them the signal is one more
reevaluation trigger, dedup-exempt only on the known-on renewal branch
as above, never a second issuance for the same demand state beyond
that renewal.

## 9. OT10 traceability walkthrough (future scenario, AC10–AC13)

OT10 is the planned recirc oracle; this section maps its steps to the
rules above so T6 can assert them. Nothing here is an executed result,
and no step asserts anything about a physical device — counts and
request values only.

1. *Startup, unknown demand, persisted `none`:* no issuance, no timer,
   `recirc-last-request` stays `none` (§5). Zero action calls.
2. *Persisted `60`/`on`, demand still unknown:* retained unchanged, no
   call, no timer, until known-on (§5). Zero action calls.
3. *Plain startup, known-on, persisted differs from `on`:* timer
   starts and the on request issues once with
   `request_parameter` = configured on-minutes (§5). If persisted
   `= on` instead: timer starts, no duplicate issuance, logged
   reconciled (§5) — and this is *not* the dedup-exempt renewal.
4. *Startup-release (expired committed consumed at startup),
   persisted `on`, known-on:* exactly one renewal issuance of the on
   value plus timer restart, exempt from dedup (§7b, §8). One
   protection-ended emission, reason `startup-release`.
5. *Unknown flap during demand:* a known-on → unknown → known-on
   sequence issues nothing extra on the unknown leg (retention, §5);
   the returning known-on establishes demand again per §2/§5.
6. *Episode expiry with demand confirmed:* renewal re-issues the on
   value and restarts the timer (§2, §4 exemption 1). Expiry with
   unknown demand instead: nothing issued, episode marked
   expired-unknown, next known-on is a fresh issue (§2).
7. *Confirmed all-off:* the 60 s debounce runs; an unknown or
   known-on flap during it cancels and restarts it (§3); on clean
   completion exactly one `request_parameter = 0` issuance, and no
   reissue while all-off persists (§3). The 0 request is the stop-now
   value, not a duty-cycle reading (§3, AC13).
8. *Disabled entry step (CR3-N6):* with every enabled entry explicit
   off but one entry disabled (probe-disabled), confirmed all-off is
   never satisfied: no 0 is issued, any pending confirmation is
   cancelled exactly as by an unknown entry, and the persisted last
   request is retained (§1, §3). All-disabled/unknown likewise never
   confirms all-off regardless of debounce length.
9. *Duplicate suppression:* a reevaluation whose value equals the
   last issued value (outside the two renewal exemptions) issues
   nothing and logs the suppression (§4).
10. *Hold pause:* under hold-active, non-fan-only-safe targets issue
    nothing and their timers pause with the last request retained;
    a fan-only-safe target continues under §2–§4 (§6). A misdeclared
    fan-only-safe action is asserted only as the named unverified
    risk, never as detected behaviour (§6).
11. *Protection-ended:* the true-to-false edge (including the
    CR3-N4 expiry-consumed-then-stand-down case) emits exactly one
    signal with a unique id; known-on reconciles once per id with a
    dedup-exempt renewal issuance; confirmed-all-off starts the
    debounce with 0-dedup unchanged; unknown/disabled retains with no
    call (§7, §8). Safety-clear alone, baseline establishment, and
    plain startup with no expired protection emit nothing (§7).
12. *Redelivery:* re-delivering the same protection-ended id produces
    no second reevaluation and no second issuance (§7).
13. *Validation:* `on < 1` is a startup error disabling the module
    with zero issuances (§1, AC13); under default configuration the
    issued on value equals 60 and the cleared value equals 0 exactly
    once (§2, §3, AC13).

All else degrades to retention or logged suppression — never to an
invented issuance, never to a 0 under unknown/disabled demand, and
nothing in this fragment claims implementation, deployment, live
inventory, or physical-device proof (R16 / AC16).
