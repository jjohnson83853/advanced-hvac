Applies to every ticket presented in Plan mode, whatever its source: chat text,
 `issue://` URL, backlog prompt or parent
plan. Presentation of a ticket is the trigger; nothing else is required.

Plan mode is read-only. Steps 0-3 run there. Step 4 (independent review) and step 5
(implementation) run only in the post-approval write lane, because the dispatch gate
refuses `code-reviewer` or `critic` without a candidate registered against a canonical
planning state, and registration writes the working tree. State that boundary in the
presented draft; never request a write exception to satisfy step 4 early.

0. Read this file before the first dispatch. A ticket handed straight to a planner
   still enters at step 1; the coordinator never authors or dispatches around it.
1. Dispatch issue-refiner. Stop for unresolved scope or split decisions.
2. Pass the refined issue plus the ticket ID and content digest to planner. The
   planner must author against the "Specification artifact contract" section in
   `agents/planner.md`. The planner must plan that ticket: every ticket acceptance criterion retained as an
   AC ID mapped to T IDs in the task ledger. A draft missing the ticket ID/digest or
   any ticket AC is a rejection, not a draft. Backlog-intake tickets usually have no
   `AC-n` anchors, so the planner must also return the exact ticket revision that
   adds an `## Acceptance anchors` section with one `- AC-n:` line per spec AC.
   Reject a draft whose ACs have no matching anchors.
3. Stage and lint before presenting, read-only:
   - persist the draft to `local://<slug>-spec-r1.md`;
   - stage the revised ticket at `local://tickets/<ticket-file>`;
   - run `node workflow-policy/spec-lint.mjs --spec <staged draft> --tickets <staging dir> --root <repo> --strict`
     and require exit 0 with the `specdd:ticket-correspondence` block present.
   Present the unchanged draft in Plan Review only when step 3 passes, labelled
   `draft: independent review pending`. Do not present a draft that fails step 3.
4. After approval, before any ticket edit, implementation task or managed feature
   dispatch, close the independent review gate:
   b. Create or select the feature's planning state (`node workflow-policy/execution-state.mjs transition <feature>`),
      then register the candidate and both reviewer descriptors and dispatch per
      `skill://dispatch-policy/review-dispatch.md`: code-reviewer first, record its
      observation, and dispatch critic only on a positive recorded code review.
   c. On rejection return the draft and findings to planner; restart at code-reviewer
      after every revision, within the S15 review budget.
5. Implementation may start only after both reviews pass and are recorded. Approval
   of the presented draft authorizes step 4; it does not replace either review.
   Do not implement from step 3 output.
