---
name: sprint-planning
description: Use when the user asks for sprint planning, sprint velocity, average story points from previous sprints, Release-to-Sprint Backlog allocation, 70/30 user-value/technical split, Story Type review, splitting Release tasks larger than 3 story points, reviewing/updating Priority and ordering Sprint Backlog tasks, assigning Sprint Backlog tasks based on GitHub teams, filling the GitHub issue Type field, or planning Start date/Target date and Effort fields for Sprint Backlog tasks for the current repository's GitHub Project.
---

# Sprint Planning

Plan the next sprint for the current repository from live GitHub Project data: discover the repository and its board, calculate average completed story points from previous sprints, review and normalize Story Types, split Release tasks larger than 3 story points into leaf subtasks of 3 points or less, select prioritized leaf Release items with a default 70% User Value / 30% Technical split by story points, move the approved leaf items to `Sprint Backlog` for the target sprint, and finish by reviewing/updating every Sprint Backlog task's Priority, ordering the Sprint Backlog from highest to lowest priority, assigning each Sprint Backlog task to the members of the matching GitHub team(s), filling every Sprint Backlog issue's GitHub issue Type field, and scheduling every Sprint Backlog task by filling its `Start date`, `Target date`, and `Effort` issue fields within the sprint's available dates.

## Scope

- Use in any git repository that has a GitHub remote and a linked GitHub Project (Projects v2).
- Do not use this skill for release notes, retrospectives, sprint reviews, or code implementation.
- Reply to the user in Persian unless they write in another language. Keep team-visible GitHub text and field values in English.
- Never assume an organization, repository, project number, field ID, option ID, or iteration ID. Discover everything from the current repository and its live project schema.
- For full sprint planning, run Steps 1–7 in order and never omit Step 7. If the user only asks to review/prioritize/order/assign/type/schedule the existing `Sprint Backlog`, run Step 1 for discovery and Step 7 only.

## Defaults

- Repository: current working directory's GitHub repository from `gh repo view`.
- Project: the Projects v2 board linked to the current repository. If the repository has multiple or no linked projects, identify the right board from its fields and items; ask the user when still ambiguous.
- User Value / Technical target: **70% / 30% by story points**.
- Capacity: `floor(average completed story points of previous sprints)` unless the user provides a capacity override.
- Target sprint: the next sprint iteration after the latest past/in-progress sprint, unless the user names a sprint.
- Source column: `Status = Release` only.
- Destination column: `Status = Sprint Backlog`, and set the sprint iteration field to the target sprint.
- Maximum task size: **3 story points** per task. Any Release task above 3 SP must be split into child tasks of at most 3 SP.
- Leaf-only rule: only issues with **zero sub-issues** may be selected and moved to `Sprint Backlog`.
- Double-count prevention: when a parent task is split, clear the parent's Story point after verifying that the children's SP sum equals the original parent SP.
- Story Type review: if the number of `User Value` tasks is lower than the number of `Technical` tasks in Release, or a Release task is missing Story Type, inspect tasks and update `Story Type` only where the issue content supports it.
- Mandatory final step: every full sprint planning run reviews all existing `Sprint Backlog` tasks, updates their `Priority`, orders them from highest to lowest priority, assigns them based on GitHub organization teams and each team's relation to the task, fills their GitHub issue `Type` field from the repository's enabled issue types, and schedules every task—regardless of whether its GitHub issue Type is `Task`, `Bug`, or `Feature`—by filling `Start date`, `Target date`, and `Effort` issue fields within the target sprint's available dates (Step 7). The only exception is an explicitly read-only/velocity-only request, which must not mutate the board or issues.
- Scheduling calendar (default): compute the target sprint's inclusive end date as `startDate + duration - 1 day` from the live iteration configuration (or use the user's stated end date if provided). Reserve the **first 1 day** and **last 3 days** of the sprint for Scrum ceremonies; never place any task's `Start date` or `Target date` on those reserved days unless the user explicitly overrides the reserve window. Schedule every open `Sprint Backlog` task (Task and Feature issue types alike) inside the remaining sprint dates. If tasks outnumber available dates, combine only compatible independent tasks on the same date when their combined load fits a working day (for example two 2-SP/4-hour tasks), preserving priority and dependency order. If tasks still cannot fit, stop and report a blocker; never schedule outside the sprint or on reserved ceremony days.
- Scheduling fields: `Start date`, `Target date`, and `Effort` are organization-level GitHub issue fields, distinct from the project's custom `Story point` and `Estimate` fields. Resolve their live IDs and `Effort` options in Step 1 and update them through `updateIssueFieldValue`; never hardcode field or option IDs.
- Do not invent estimates. Only allocate story points to newly split children while preserving the parent's original total, and clear the parent's story point after a verified split. Do not arbitrarily change existing leaf Story point or `Estimate` values, change project `Story Type`, reassign owners outside the team-based assignment in Step 7e, or move items from `Product Backlog` or other columns.

## Workflow

### 1. Discover the repository, project, and target sprint

Run these from the current repository:

```bash
REPO_FULL=$(gh repo view --json nameWithOwner -q .nameWithOwner)
OWNER="${REPO_FULL%/*}"
NAME="${REPO_FULL#*/}"
```

If `gh repo view` fails, stop and tell the user the working directory is not connected to a GitHub repository.

Find Projects v2 boards linked to the repository:

```bash
gh api graphql -f query='
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    id
    nameWithOwner
    owner { __typename login }
    projectsV2(first: 20) {
      nodes { id number title }
    }
    issueTypes(first: 20) {
      nodes { id name description color isEnabled }
    }
  }
}' -f owner="$OWNER" -f name="$NAME"
```

Record the repository owner `login` and `__typename` (`Organization` or `User`) for Step 7 team discovery. Organization teams exist only when the owner is an `Organization`. Record the repository's enabled issue types (`isEnabled: true`) for Step 7f; these are the allowed values of the GitHub issue `Type` field.

Resolve organization-level issue fields. These are not guaranteed to appear in project `fields` (for example `Priority`, `Start date`, `Target date`, and `Effort`):

```bash
gh api graphql -f query='
query($org: String!) {
  organization(login: $org) {
    issueFields(first: 50) {
      nodes {
        __typename
        ... on IssueFieldSingleSelect {
          id
          name
          description
          options { id name description }
        }
        ... on IssueFieldDate { id name description }
        ... on IssueFieldNumber { id name description }
      }
    }
  }
}' -f org="$OWNER"
```

If the repository owner is not an `Organization`, organization issue fields are unavailable; report the missing scheduling fields and ask the user how to proceed rather than guessing.

Project selection rules:

1. If the user explicitly names a project number, title, or owner, resolve that project.
2. If the repository has exactly one linked project, select it.
3. If several projects are linked, inspect their fields and items and choose the board that contains this repository's issues and has the required planning fields. If multiple boards still qualify, ask the user which project to use.
4. If the repository has no linked project, you may list owner projects with `gh project list --owner "$OWNER" --limit 100 --format json` and check their fields and repository items. Ask the user before choosing if more than one plausible board exists.
5. Never guess or silently use another repository's board.

Resolve the live project schema:

```bash
gh api graphql -f query='
query($projectId: ID!) {
  node(id: $projectId) {
    ... on ProjectV2 {
      id
      title
      fields(first: 50) {
        nodes {
          ... on ProjectV2FieldCommon { id name dataType }
          ... on ProjectV2SingleSelectField {
            id
            name
            isIssueField
            options { id name }
            issueField {
              ... on IssueFieldSingleSelect { id name options { id name } }
            }
          }
          ... on ProjectV2IterationField {
            id
            name
            configuration {
              iterations { id title startDate duration }
              completedIterations { id title startDate duration }
            }
          }
        }
      }
    }
  }
}' -f projectId="$PROJECT_ID"
```

Validate required fields by name and resolve their IDs and option IDs fresh every run:

- `Status` single-select containing options `Release`, `Sprint Backlog`, and `Done`
- Story-point number field (`Story point`, or an equivalent exact field name the user confirms)
- `Story Type` single-select containing options `User Value` and `Technical`
- Sprint iteration field (`Sprint`, or `Iteration` if that is the board's iteration field)
- `Priority` single-select field; it may be issue-field-derived (`isIssueField: true`) or a custom project field (`isIssueField: false`). For an issue field, read options and IDs from `issueField.options` or organization issue fields; for a custom field, read them from `options`. Step 7 uses this field to prioritize and order the `Sprint Backlog`.
- `Assignees` built-in field (`dataType = ASSIGNEES`, or the equivalent built-in assignees field); it reflects issue assignees and cannot be set through a project single-select/number field mutation. Step 7e assigns issues through the issue API; Step 7h verifies this field.
- GitHub issue types from `repository.issueTypes` (`id`, `name`, `description`, `color`, `isEnabled`); only use enabled types. This is the GitHub issue `Type` field, which is distinct from the project's `Story Type` field. Step 7f fills it.
- Organization issue fields `Start date` (`IssueFieldDate`) and `Target date` (`IssueFieldDate`), with exact live names or user-confirmed mappings, plus `Effort` (`IssueFieldSingleSelect`, options such as `High`/`Medium`/`Low` or live equivalents). Resolve their IDs and option IDs fresh every run; Step 7g fills them for every Sprint Backlog task.
- Do not mix `Story point` with a separate `Estimate` field or with the issue-level `Effort` field; `Estimate` (if present) is a separate numeric project field and must not be overwritten by the scheduling step.

If a required field or option is missing or renamed, stop and report the mismatch and ask the user how to map it. Do not hardcode IDs; use values resolved from the live schema.

Determine the target and historical sprints:

1. If the user names a sprint (for example `Sprint 4`), resolve that iteration by title.
2. Otherwise sort iterations by `startDate` and choose the next upcoming iteration after the current/latest sprint.
3. If the target sprint does not exist, report the missing iteration and ask the user whether to create it before moving anything. Do not silently create or overwrite the iteration field.
4. Historical sprints are iterations before the target that are past or reported complete and have recorded story points. Include an iteration that GitHub still lists as active if its end date has passed and its work is Done; exclude the target and future sprints.
5. If there is no active/upcoming target and no sprint was named, ask the user which sprint to plan.
6. For the resolved target iteration, record its `startDate`, `duration`, and computed inclusive end date (`startDate + duration - 1 day`, unless the user states a different end date). Use this window for the mandatory schedule plan in Step 7g.

### 2. Calculate average completed story points

Fetch all project items with their field values and issue metadata. Paginate with `items(first: 100, after: $cursor)` until `hasNextPage` is false. Read at least:

- project item ID
- content type, issue number, title, state, URL
- `Status`
- `Story point`
- `Story Type`
- Sprint iteration title and ID
- `Priority` if populated; read both `ProjectV2ItemFieldSingleSelectValue` (custom field) and `ProjectV2ItemIssueFieldValue.issueFieldValue` (issue-field-derived) value shapes
- labels and issue body when checking dependencies
- sub-issue links when checking parent/child overlap

For each historical sprint:

1. Count only project items whose content is an Issue with `Status = Done`.
2. Sum the numeric Story point value for each unique issue once.
3. Ignore pull requests, draft items, duplicate project entries, and open items when calculating completed points.
4. Report any Done issue with a missing or non-numeric story point as a data gap; do not invent a value.

Calculate:

- `completed_sp(sprint)` for each historical sprint
- `average = sum(completed_sp) / number_of_historical_sprints`
- `capacity = floor(average)` unless the user gave an explicit capacity override

Show the per-sprint calculation, the average to one decimal place, the rounded-down capacity, and any incomplete/unestimated data. If there are no historical sprints with completed points, stop and ask the user for a capacity.

### 3. Normalize Story Types, split oversized tasks, and build the candidate pool

Work from open `Release` issues. Complete the Story Type review and task splitting before selecting items. Include every proposed change in the preview and apply the changes only after approval.

#### 3a. Review and update Story Type

1. Fetch all open Release issues with title, body, acceptance criteria, labels, `Story Type`, parent/sub-issue context, and Story point.
2. Count Release tasks by Story Type, including tasks with a missing value. Compare the number of `User Value` tasks with the number of `Technical` tasks. Check again after planned splits.
3. Always review tasks with a missing Story Type. When the `User Value` count is lower than the `Technical` count, also review Release tasks whose current type looks questionable based on their content.
4. Classify by the actual outcome:
   - `User Value`: directly delivers an end-user workflow, user-facing UI/API capability, business feature, or user story outcome.
   - `Technical`: enables delivery without a direct end-user outcome, such as infrastructure, refactoring, CI/CD, documentation/tooling, internal plumbing, or isolated test coverage.
5. Update Story Type when the evidence is clear. Never reclassify a task only to change counts or force the 70/30 ratio. Leave ambiguous tasks unchanged and list them for the user.
6. For each proposed update, record the issue, old type, new type, and one-line rationale. Recompute type counts and eligible SP after the approved updates.

#### 3b. Split Release tasks larger than 3 story points

Find every open Release issue with a numeric Story point greater than 3.

1. If the issue already has sub-issues, do not create duplicate children. Inspect its child breakdown:
   - If the children represent the work and carry recorded SP, schedule clearing the parent's Story point after verification.
   - If children are missing SP or are not a valid breakdown, report the parent as needs refinement instead of creating duplicates.
2. If it has no sub-issues, split it into meaningful child tasks based on its title, body, acceptance criteria, and labels:
   - Create at least `ceil(parent_sp / 3)` child issues. Every child must have a positive integer Story point of at most `3`.
   - Allocate child SP so the children sum exactly to the parent's original Story point (for example `5 -> 3 + 2`, `7 -> 3 + 2 + 2`, `8 -> 3 + 3 + 2`). Follow natural work boundaries rather than arbitrary cutting.
   - Give each child a clear title, body, and acceptance criteria. Link each child as a GitHub sub-issue of the parent.
   - Add each child to the selected project with `Status = Release`, the reviewed Story Type (same as the parent unless the child scope clearly belongs to the other type), its allocated Story point, and empty sprint. Copy relevant labels and milestone from the parent.
   - Keep the parent in `Release` as a tracking parent. The parent is never selected or moved to `Sprint Backlog`; its leaf children are the selectable tasks.
3. Clear the parent's Story point only after all children exist, are linked as sub-issues, are in the project, have valid SP of at most 3, and the children's SP sum equals the parent's original SP. Do not clear the parent SP before this verification.
4. If any split step fails, leave the parent's Story point intact and do not move any item from that split. Report the partial state and stop.
5. If mutations are not approved yet, include the planned split and child SP allocation in the preview and compute selection on that proposed post-split state. Never count both parent SP and child SP in capacity or ratio.

#### 3c. Build the leaf candidate pool

After the planned or applied preparation above, build candidates from open `Release` issues. A candidate is eligible only when:

- `Status` is `Release` and the content is an open Issue
- the issue has **no sub-issues** (`subIssues.totalCount == 0`); any issue with sub-issues stays in `Release` as a parent/tracker
- Story point is a positive number (for planned split children, use their proposed SP)
- `Story Type` is exactly `User Value` or `Technical`
- its prerequisite is Done or also selected

Rules:

- Only leaf issues with zero sub-issues may move to `Sprint Backlog`.
- Do not include an issue without story points in capacity calculations. List unestimated or untyped Release items separately as blocked/needs refinement.
- Do not select a task whose prerequisite is neither Done nor also selected. Check issue bodies and sub-issue links for dependencies such as `Blocks`, `Blocked by`, `Depends on`, or a parent/child relationship. If a prerequisite is in another column, report it instead of moving it from another column.

Resolve priority in this order:

1. Explicit priority order given by the user in the current request.
2. Populated `Priority` project field values.
3. Priority-like labels if present.
4. Project item order (the board's current top-to-bottom order).
5. Dependency order: unblocked prerequisites before tasks that depend on them.

Interpret populated `Priority` values using the live option order resolved in Step 1 (`Urgent`/`P0`/`Critical` > `High`/`P1` > `Medium`/`P2` > `Low`/`P3`; use the board's configured order if names differ). Never assume IDs. If a custom Priority field has no configured options, state the fallback priority source used in the preview and ask the user to confirm the priority scale when tied choices would change the selected sprint.

Also calculate eligible task counts and story points by type, for example `User Value: 6 SP / 2 tasks`, `Technical: 12 SP / 5 tasks`.

### 4. Select items with the 70/30 rule

Default to 70% User Value and 30% Technical measured by committed story points, not by issue count. Select only eligible **leaf tasks with zero sub-issues**; never select a parent tracker that has sub-issues.

Given capacity `C`, ratio `u = 0.70`, and `t = 0.30`:

- `user_value_target = C * u`
- `technical_target = C * t`

Selection requirements:

1. Selected total story points must not exceed `C`.
2. Every selected item must have zero sub-issues. Parent tasks remain in `Release`; only child tasks created by a split or existing leaf tasks may be selected.
3. When a split is planned or applied, count only the child SP and ignore the parent's SP (the parent SP is cleared after a verified split). Never count parent and child SP together.
4. Prefer combinations in which `selected_user_value_sp / selected_total_sp` is as close as possible to `u`, with a default tolerance of about 5 percentage points or 1 story point, whichever is more practical for discrete estimates.
5. Respect priority order within each type. Take the highest-priority eligible User Value items until near the User Value target, then the highest-priority Technical items until near the Technical target.
6. Use remaining capacity only when the next item keeps the actual split within tolerance; never fill remaining capacity with extra Technical items just to hit capacity.
7. If discrete story point sizes prevent an exact ratio, show the best valid combination and explain the actual split.
8. If there are not enough estimated User Value items to reach the 70% target, stop the selection and report a blocker. Do not silently replace the missing User Value share with Technical work. Offer options: estimate/add User Value items, lower total capacity, use a user-approved different ratio, or explicitly approve technical prerequisites only.
9. If there are not enough Technical items to reach the 30% target, report the gap and ask whether to proceed with the higher User Value share or wait for Technical candidates.
10. If the user overrides the ratio (for example `80/20`), use the override for this run and show it in the preview. If the user overrides capacity, use that number instead of the computed average.

### 5. Preview before changing the board

Present a concise planning report before any mutation:

- Historical velocity table: sprint, Done items, completed story points, data gaps
- Average completed SP, rounding rule, and effective capacity
- Target sprint name and iteration ID
- Story Type review: counts before and after planned updates, proposed changes (`issue: old -> new`, rationale), and ambiguous tasks left unchanged
- Planned splits: parent issue, original SP, confirmation that parent SP will be cleared, child titles and proposed SP (each at most 3), and where children will start (`Release`)
- Selected leaf tasks table: issue number and title, Story Type, SP, priority rank/source, dependency reason, sub-issue count (must be 0), and intended action (`Release -> Sprint Backlog`, sprint set to target)
- Sprint Backlog prioritization (mandatory Step 7 preview): every existing Sprint Backlog task with current Priority -> proposed Priority, one-line rationale, dependency/blocker notes, and the proposed highest-to-lowest final order. Include this even when no new items are moved or when the user only asked to review/prioritize/reorder existing Sprint Backlog tasks.
- Sprint Backlog assignment (mandatory Step 7e preview): every existing Sprint Backlog task with current -> proposed assignees, matched GitHub team(s), the relation/evidence used to match each team (task label, content/domain keyword, repository link, or team hierarchy), and any unmapped or over-limit blockers. Include this even when no new items are moved or when the user only asked to assign existing Sprint Backlog tasks.
- Sprint Backlog GitHub issue Type (mandatory Step 7f preview): every existing Sprint Backlog task with current -> proposed GitHub issue Type (`Task`, `Bug`, `Feature`, or the repository's enabled custom type), one-line rationale, and any blocker when no enabled type fits. Clearly distinguish this from the project's `Story Type`.
- Sprint Backlog schedule (mandatory Step 7g preview): computed sprint start/end dates, reserved Scrum ceremony days (default first 1 day and last 3 days), available dates, and every Sprint Backlog task (both `Task` and `Feature` issue types) with current -> proposed `Start date`, `Target date`, and `Effort`, rationale, date-slot load, dependency check, and any date/capacity blocker.
- Totals: selected SP, User Value SP and percent, Technical SP and percent, unused capacity
- Excluded/blocked list: all parent tasks with sub-issues, unestimated items, missing Story Type, dependency blockers, split problems, assignment blockers, Type blockers, scheduling blockers, and items left in Release

If the user did not explicitly ask to move/apply/execute the plan, ask for confirmation after showing the preview. Make clear that approval covers Story Type updates, creating/linking split children, clearing the split parent's Story point, moving selected leaf tasks, updating Sprint Backlog Priority values, reordering Sprint Backlog items, setting issue assignees from matching GitHub teams, filling GitHub issue Type values, and filling `Start date`, `Target date`, and `Effort` issue fields. If the user explicitly asks to apply the plan (including a direct request to prioritize/order/assign/type/schedule the Sprint Backlog), perform the mutations after building the same validation, then report the verified result.

### 6. Apply approved changes

Only after approval (or an explicit apply request), perform the approved changes in this order: Story Type updates, splits, re-validation, moving leaf tasks, then the mandatory Step 7 Sprint Backlog prioritization, ordering, team-based assignment, GitHub issue Type filling, and scheduling with `Start date`/`Target date`/`Effort` filling. Do not change unrelated fields.

#### 6a. Apply Story Type updates

Use the single-select update mutation with the resolved `Story Type` field ID and the resolved `User Value` or `Technical` option ID.

#### 6b. Create split children and clear the parent's Story point

For each approved split:

1. Create each child issue in the current repository, with clear title/body/acceptance criteria.
2. Add each child to the selected project with `addProjectV2ItemById`, then set its project fields: `Status = Release`, reviewed Story Type, allocated Story point of at most 3, and empty sprint.
3. Link each child as a GitHub sub-issue of the parent using `addSubIssue`:

```bash
gh api graphql -f query='
mutation($issueId: ID!, $subIssueId: ID!) {
  addSubIssue(input: { issueId: $issueId, subIssueId: $subIssueId }) {
    issue { id }
    subIssue { id }
  }
}' -f issueId="$PARENT_ISSUE_ID" -f subIssueId="$CHILD_ISSUE_ID"
```

4. Verify every child exists, is linked to the parent, is in the project, has Story point of at most 3, and that the children's SP sum equals the parent's original SP.
5. Only after that verification, clear the parent's Story point field:

```bash
gh api graphql -f query='
mutation($projectId: ID!, $itemId: ID!, $fieldId: ID!) {
  clearProjectV2ItemFieldValue(input: {
    projectId: $projectId
    itemId: $itemId
    fieldId: $fieldId
  }) {
    projectV2Item { id }
  }
}' \
  -f projectId="$PROJECT_ID" \
  -f itemId="$PARENT_ITEM_ID" \
  -f fieldId="$STORY_POINT_FIELD_ID"
```

If any split step fails, do not clear the parent's Story point; report the partial state and stop without moving any item from that split.

#### 6c. Re-validate before moving tasks

Re-fetch the project items and verify that the approved Story Type updates and splits were applied as previewed. Confirm that:

- every selected item has zero sub-issues
- split parents remain in `Release` and have no Story point
- each split child's SP is at most 3 and the children's sum matches the original parent SP
- selected items still match the approved preview

If the live state differs materially from the preview, stop and show the updated plan instead of moving unexpected items.

#### 6d. Move only leaf tasks to Sprint Backlog

Set Status to `Sprint Backlog` for each approved leaf item using the resolved `Status` field ID and `Sprint Backlog` option ID:

```bash
gh api graphql -f query='
mutation($projectId: ID!, $itemId: ID!, $fieldId: ID!, $optionId: String!) {
  updateProjectV2ItemFieldValue(input: {
    projectId: $projectId
    itemId: $itemId
    fieldId: $fieldId
    value: { singleSelectOptionId: $optionId }
  }) {
    projectV2Item { id }
  }
}' \
  -f projectId="$PROJECT_ID" \
  -f itemId="$ITEM_ID" \
  -f fieldId="$STATUS_FIELD_ID" \
  -f optionId="$SPRINT_BACKLOG_OPTION_ID"
```

Set the sprint iteration field to the target iteration using the resolved iteration field ID and target iteration ID:

```bash
gh api graphql -f query='
mutation($projectId: ID!, $itemId: ID!, $fieldId: ID!, $iterationId: String!) {
  updateProjectV2ItemFieldValue(input: {
    projectId: $projectId
    itemId: $itemId
    fieldId: $fieldId
    value: { iterationId: $iterationId }
  }) {
    projectV2Item { id }
  }
}' \
  -f projectId="$PROJECT_ID" \
  -f itemId="$ITEM_ID" \
  -f fieldId="$SPRINT_FIELD_ID" \
  -f iterationId="$TARGET_ITERATION_ID"
```

Resolve actual field IDs, option IDs, item IDs, parent/child issue IDs, and iteration ID from the live schema before mutating. If an item already has the desired values, skip the redundant mutation.

After applying, re-fetch the project and verify:

- every selected task has `Status = Sprint Backlog`, sprint = target iteration, and zero sub-issues
- every approved Story Type update is present
- each split parent remains in `Release`, is not in `Sprint Backlog`, and its Story point is cleared
- each split child has SP of at most 3 and the children's total equals the original parent SP
- no unapproved item changed

Report each applied issue, Story Type update, split, final actual ratio, and any errors. If a mutation fails partway through, stop and report exactly which items were changed and which were not; do not retry blindly or move additional items.

### 7. Review, prioritize, order, assign, type, and schedule the Sprint Backlog (mandatory every run)

Run this step at the end of every full sprint planning invocation, even when no new items were moved or the user only asked to review, prioritize, reorder, assign, set Type, or schedule/date existing Sprint Backlog tasks. If the user explicitly requests a read-only/velocity-only report, include proposed priorities, order, assignees, issue Types, Start dates, Target dates, and Effort in the preview but do not mutate the board or issues.

#### 7a. Resolve how Priority is configured

Inspect the live `Priority` field from Step 1:

- If `isIssueField` is `true`, the project field is derived from an organization-level issue field (`issueField { ... on IssueFieldSingleSelect { id name options { id name } } }`). Read option IDs from `issueField.options`; the project field's own `options` list may be empty. Update values with `updateIssueFieldValue` and verify via the project item's `ProjectV2ItemIssueFieldValue.issueFieldValue` or the issue's `issueFieldValues`.
- If `isIssueField` is `false`, it is a custom single-select project field. Read option IDs from the project field's `options` and update values with `updateProjectV2ItemFieldValue`.
- Determine highest-to-lowest option order from the live field: semantic names `Urgent`/`Critical`/`P0` > `High`/`P1` > `Medium`/`Normal`/`P2` > `Low`/`P3`; if names differ, use the options' configured order and state the mapping. Never hardcode IDs.
- Never call `updateProjectV2Field` or `updateProjectV2ItemFieldValue` for an issue-field-derived Priority; GitHub rejects or ignores them. If Priority is missing, or a custom Priority field has no options, report a blocker and ask the user which options/scale to use rather than inventing schema changes.

#### 7b. Review every Sprint Backlog task

Fetch every open Issue currently in `Status = Sprint Backlog` (all such items, not only items moved in this run), in current project order. For each task read number, title, body, acceptance criteria, labels, Story Type, Story point, current Priority, current assignees, current GitHub issue Type (`issueType { id name }`), current Start date/Target date/Effort issue-field values, parent/sub-issue links, and dependency lines (`Blocks`, `Blocked by`, `Depends on`, prerequisite references, parent/child). Review the content, not just the title.

Assign every Sprint Backlog task one priority option using this rubric:

1. Highest tier (`Urgent`/`P0`/`Critical`): foundational blockers/prerequisites that unblock multiple Sprint Backlog tasks, core model/API/contract foundations on the critical path, or explicit top priority from the user.
2. High tier (`High`/`P1`): committed core user-value flows and the backend/frontend enablers directly required by them; critical security, authorization, or stock/data-integrity paths.
3. Medium tier (`Medium`/`P2`): secondary or dependent flows that follow the core path; valuable work that does not block the sprint's core outcome.
4. Low tier (`Low`/`P3`): optional/non-blocking enhancements, polish, alerts/thresholds, or nice-to-haves that can be deferred without breaking the sprint goal.

Review rules:

- Keep an existing Priority only when the evidence still matches the rubric; update it when content, dependencies, or risk justify a change.
- Prerequisites must have priority greater than or equal to their dependents and must appear before dependents in the final order.
- If a prerequisite is not Done and not also in `Sprint Backlog` (or is missing), report the dependent as at risk/blocked; do not change columns or silently move items from other columns.
- Tie-break within the same priority by: (1) prerequisite before dependent, (2) number of Sprint Backlog tasks it unblocks (descending), (3) direct user-value/impact, (4) lower SP when impact is equivalent, (5) existing board order.
- Record for every task: issue number, old Priority, new Priority, one-line rationale, and any dependency/blocker note.

#### 7c. Update Priority values

Apply the reviewed priorities, skipping mutations where the live value already matches. For an issue-field-derived Priority use:

```bash
gh api graphql -f query='
mutation($issueId: ID!, $fieldId: ID!, $optionId: ID!) {
  updateIssueFieldValue(input: {
    issueId: $issueId
    issueField: {
      fieldId: $fieldId
      singleSelectOptionId: $optionId
    }
  }) {
    issue { number }
    issueFieldValue {
      ... on IssueFieldSingleSelectValue { name value optionId }
    }
  }
}' \
  -f issueId="$ISSUE_ID" \
  -f fieldId="$PRIORITY_ISSUE_FIELD_ID" \
  -f optionId="$PRIORITY_OPTION_ID"
```

For a custom single-select Priority field use:

```bash
gh api graphql -f query='
mutation($projectId: ID!, $itemId: ID!, $fieldId: ID!, $optionId: String!) {
  updateProjectV2ItemFieldValue(input: {
    projectId: $projectId
    itemId: $itemId
    fieldId: $fieldId
    value: { singleSelectOptionId: $optionId }
  }) {
    projectV2Item { id }
  }
}' \
  -f projectId="$PROJECT_ID" \
  -f itemId="$ITEM_ID" \
  -f fieldId="$PRIORITY_FIELD_ID" \
  -f optionId="$PRIORITY_OPTION_ID"
```

Resolve `$ISSUE_ID`, `$PRIORITY_ISSUE_FIELD_ID` (`issueField.id`), `$PRIORITY_FIELD_ID` (custom project field ID), and `$PRIORITY_OPTION_ID` from the live schema. Do not assume option IDs or reuse old IDs.

#### 7d. Order Sprint Backlog tasks from highest to lowest priority

After updating Priority, sort all Sprint Backlog items by reviewed priority rank descending, then by the tie-breakers in 7b. The final order must place prerequisites before dependents.

Apply the order with `updateProjectV2ItemPosition` as a sequential chain:

- Move the first item to the top with no `afterId`.
- Move each subsequent item with `afterId` equal to the previous item's `itemId`, so the ordered Sprint Backlog items are contiguous at the top of the project and the relative order of items in other columns is preserved.
- Use the resolved `projectId` and each project `itemId`; never use issue numbers as item IDs.

```bash
gh api graphql -f query='
mutation($projectId: ID!, $itemId: ID!, $afterId: ID!) {
  updateProjectV2ItemPosition(input: {
    projectId: $projectId
    itemId: $itemId
    afterId: $afterId
  }) {
    clientMutationId
  }
}'
```

For the first item, send a separate mutation that omits `afterId` from the input. If any position update fails, stop and report which items moved; do not claim the column is ordered.

#### 7e. Assign Sprint Backlog tasks using GitHub teams

For every Sprint Backlog task, resolve the relevant GitHub organization team(s) and assign the task to their members. Never hardcode team names, team IDs, or member logins; discover them live.

1. Discover the repository owner's GitHub organization teams from Step 1 (skip this lookup when the repository owner is a `User`, since organization teams do not exist there). Paginate teams, members, and repositories:

```bash
gh api graphql -f query='
query($org: String!, $cursor: String) {
  organization(login: $org) {
    teams(first: 100, after: $cursor) {
      pageInfo { hasNextPage endCursor }
      nodes {
        id
        name
        slug
        description
        parentTeam { name slug }
        members(first: 100) {
          pageInfo { hasNextPage endCursor }
          nodes { login name }
        }
        repositories(first: 100) {
          nodes { nameWithOwner }
        }
      }
    }
  }
}' -f org="$OWNER"
```

Omit the `cursor` argument/variable on the first page, then add it with the previous page's `endCursor` while `pageInfo.hasNextPage` is true. Also paginate nested member connections when `members.pageInfo.hasNextPage` is true.

If organization/team access is unavailable, report the blocker, preserve existing assignees, and do not guess.

2. Build a team catalog with exact team name, slug, description, parent/child hierarchy, active member logins, and whether the team has access to the current repository (its `repositories` list includes the current `OWNER/NAME`).

3. Match each task to team(s) using evidence in this priority order:

   - **Task domain match:** team `name`, `slug`, or `description` matches the task's labels, title, body, acceptance criteria, or Story Type domain. Use case-insensitive token matching and common synonyms: backend/API/server/database/model/endpoint/serializer/service; frontend/UI/client/component/form/view/screen; QA/test/testing/e2e; DevOps/Deploy/InfraStructure/CI/CD/pipeline/Docker; Security/auth/permissions; documentation/docs/ADR.
   - **Repository relation:** when teams tie on domain match, prefer teams whose `repositories` includes the current repository. Generic teams such as `Developers`, `owners`, or `engineering` are only fallbacks when no specific domain team matches.
   - **Team hierarchy:** follow `parentTeam`/child-team relationships. Match the most specific child team first; do not also assign an ancestor team when a descendant already matches, unless the task spans domains covered by multiple child teams. If a matched team has no direct members, use its nearest ancestor team's members only if that ancestor is still domain-relevant.

   If multiple domain teams match a task (for example a task touching both Backend and Frontend), combine their members, deduplicated by login. If no team matches, report the task as unmapped; preserve existing assignees if they already belong to a relevant organization team, otherwise ask the user rather than assigning a random user. Do not use unrelated organization members, repository owners, or the authenticated user merely as a default.

4. Resolve final assignees from the matched team members:

   - GitHub issues can only be assigned to individual users, not teams. Set the issue assignees to the deduplicated active members of the matched team(s).
   - If the resolved set exceeds GitHub's 10-assignee limit, do not truncate arbitrarily; report the blocker and ask the user to narrow the team/assignees.
   - If a current assignee is already in the resolved member set, keep them. Preview removal of current assignees who are not in the resolved set and addition of missing members.
   - Record for each task: matched team(s), matching evidence, member logins, current assignees -> final assignees, and any blocker.

5. Apply the approved assignee changes through the issue API. The project's built-in `Assignees` field updates automatically from issue assignees; never try to set it with a project single-select/number field mutation. For each issue, add missing assignees and remove unapproved existing assignees:

```bash
gh issue edit "$ISSUE_NUMBER" --add-assignee "$ASSIGNEE_LOGIN"
gh issue edit "$ISSUE_NUMBER" --remove-assignee "$OLD_ASSIGNEE_LOGIN"
```

Skip add/remove calls that are already satisfied. If an assignment mutation fails, stop and report which tasks were updated and which were not.

#### 7f. Fill the GitHub issue Type for Sprint Backlog tasks

GitHub issue `Type` is a GitHub issue property, not the project's `Story Type` field. Use the repository's enabled issue types resolved in Step 1 (`repository.issueTypes`, filtering `isEnabled: true`). Never hardcode type names or IDs, and do not create/rename issue types or modify project `Story Type` here.

1. For every Sprint Backlog task, review the current GitHub issue `Type` (`issueType { id name }`), title, body, acceptance criteria, labels, and project `Story Type`.
2. Choose the best matching enabled issue type:
   - `Bug`: clear defects, regressions, broken behavior, or bug-fix work.
   - `Feature`: new user-facing capability, enhancement, or user story; normally tasks with project `Story Type = User Value`.
   - `Task`: engineering enablers, implementation/chore work, refactoring, tests, CI/infrastructure, or documentation; normally tasks with project `Story Type = Technical`.
   - If the repository defines custom enabled issue types, match by their live names/descriptions. If no enabled type fits or the match is ambiguous, report the task as a blocker and ask the user; do not guess.
3. Record for every task: issue number, current issue Type -> proposed GitHub issue Type, one-line rationale, and any blocker.
4. Apply approved Type values using the issue GraphQL mutation. Resolve `$ISSUE_ID` from the repository issue and `$ISSUE_TYPE_ID` from the live enabled issue types; skip mutations where the current Type already matches:

```bash
gh api graphql -f query='
mutation($issueId: ID!, $issueTypeId: ID!) {
  updateIssueIssueType(input: {
    issueId: $issueId
    issueTypeId: $issueTypeId
  }) {
    issue {
      number
      issueType { id name }
    }
  }
}'
```

If a Type update fails, stop and report which tasks were updated and which were not. Do not continue to claim completion or overwrite project `Story Type`.

#### 7g. Plan and fill Start date, Target date, and Effort for every Sprint Backlog task

Run this for every open Issue currently in `Status = Sprint Backlog`, for both `Feature` and `Task` issue types. Use the final order from 7d and the organization issue fields resolved in Step 1: `Start date` and `Target date` (`IssueFieldDate`) and `Effort` (`IssueFieldSingleSelect`). Never hardcode field IDs or option IDs, and never use project custom field mutations (`updateProjectV2ItemFieldValue`) for these fields; update them through `updateIssueFieldValue`. If a required field or option is missing, report a blocker and ask the user rather than guessing.

1. **Compute the scheduling calendar.** Use the target iteration's `startDate` and `duration`; the inclusive end date is `startDate + duration - 1 day`, unless the user stated a different end date. By default reserve the **first 1 day** and **last 3 days** of the sprint for Scrum ceremonies. No task may have a `Start date` or `Target date` on a reserved day. If the user provides explicit ceremony or non-working dates, use the user's overrides instead. Build the ordered list of all remaining available calendar dates inside the sprint window and report the window, reserved dates, and available date count.
2. **Build the scheduling queue.** Take all Sprint Backlog tasks in final priority/dependency order from 7d. Record for each task: issue number, title, GitHub issue Type, Story Type, Story point, dependencies/prerequisites (from body, `Blocks`, `Blocked by`, `Depends on`, parent/child links), current Start date/Target date/Effort, and numeric `Estimate` hours if that field exists. A prerequisite's `Target date` must be less than or equal to its dependent's `Start date`; never schedule a dependent before its prerequisite.
3. **Allocate dates.**
   - If the number of tasks is less than or equal to the number of available dates, assign one task per available date in final order; set both `Start date` and `Target date` to that date for a single-day task, and skip all reserved dates.
   - If tasks outnumber available dates, combine only compatible independent tasks on the same available date in order, preferring adjacent low-SP tasks. Combined daily load must not exceed `4 SP`, or combined numeric `Estimate` must not exceed `8 hours` when that field exists; never combine a dependent with its prerequisite on the same date, and preserve prerequisite-before-dependent ordering across dates. Do not place more than two tasks on one date unless the user explicitly allows it.
   - If tasks still cannot fit, stop and report a blocker with the deficit and ask whether to extend the date range, reduce scope, or split tasks. Never schedule outside the sprint window or on reserved Scrum ceremony dates.
   - Keep every date within the sprint start..inclusive end, outside reserved dates, and `Start date <= Target date`. If one task's load genuinely exceeds one working day and spans consecutive available dates, set its `Start date` to the first available date and `Target date` to its last available date, then continue the next task on the next available date; otherwise keep single-day slots.
4. **Determine Effort relative to the sprint work.** Use the live `Effort` options (typically `High`, `Medium`, `Low`; map custom option names by meaning/order and ask if ambiguous):
   - `High`: largest, cross-layer, or risk-heavy work such as multiple endpoints/layers/components, security/RBAC, data-integrity, concurrency/atomicity, broad acceptance criteria, or the highest SP tier in the Sprint Backlog.
   - `Medium`: standard implementation work with moderate scope and normal tests/integration.
   - `Low`: small isolated changes, simple config/threshold/docs/polish, or lower-SP/simple-scope work.
   Rank tasks relative to one another across the whole Sprint Backlog; do not map Story Type to Effort blindly.
5. **Record and preview.** For every task record: issue number, old -> proposed `Start date`, old -> proposed `Target date`, old -> proposed `Effort`, rationale, day/slot load, dependency check, and any date-capacity blocker. Include this in the Step 5 preview even when no new items were moved. If the request is read-only/velocity-only, stop at the preview and do not mutate.
6. **Apply approved scheduling values**, skipping mutations where the live value already matches. Use ISO `YYYY-MM-DD` dates:

```bash
gh api graphql -f query='
mutation($issueId: ID!, $fieldId: ID!, $dateValue: String!) {
  updateIssueFieldValue(input: {
    issueId: $issueId
    issueField: {
      fieldId: $fieldId
      dateValue: $dateValue
    }
  }) {
    issue { number }
  }
}' \
  -f issueId="$ISSUE_ID" \
  -f fieldId="$START_OR_TARGET_DATE_FIELD_ID" \
  -f dateValue="$DATE_YYYY_MM_DD"

gh api graphql -f query='
mutation($issueId: ID!, $fieldId: ID!, $optionId: ID!) {
  updateIssueFieldValue(input: {
    issueId: $issueId
    issueField: {
      fieldId: $fieldId
      singleSelectOptionId: $optionId
    }
  }) {
    issue { number }
  }
}' \
  -f issueId="$ISSUE_ID" \
  -f fieldId="$EFFORT_ISSUE_FIELD_ID" \
  -f optionId="$EFFORT_OPTION_ID"
```

Resolve `$ISSUE_ID`, `$START_OR_TARGET_DATE_FIELD_ID`, `$EFFORT_ISSUE_FIELD_ID`, and `$EFFORT_OPTION_ID` from the live schema. If any scheduling mutation fails, stop and report which tasks have updated values and which do not; do not claim completion or silently change unrelated fields.

#### 7h. Verify Priority, order, assignees, issue Type, and schedule

Re-fetch project items in project order and the live issue/project `Priority`, issue `assignees`, issue `issueType`, and issue field values (`Start date`, `Target date`, `Effort`). Confirm:

- every Sprint Backlog task has the reviewed Priority value (read from `issueFieldValue` for issue-derived fields)
- filtering project items by `Status = Sprint Backlog` returns the tasks in the exact intended highest-to-lowest order
- every Sprint Backlog task's issue `assignees` and the project `Assignees` field match the resolved team-member set; report any unmapped task explicitly
- every Sprint Backlog task's GitHub `issueType` matches the reviewed Type value; report any blocker or skipped task explicitly
- every Sprint Backlog task (Task and Feature alike) has `Start date`, `Target date`, and `Effort` populated; dates are inside the target sprint window, avoid all reserved Scrum ceremony dates, satisfy `Start date <= Target date`, respect prerequisite/dependent ordering, and every task is scheduled; report any missing or blocker explicitly
- all tasks remain in `Sprint Backlog` and no unapproved item, status, or field changed
- any skipped update or failure is reported explicitly

Include the final ordered table (order, issue, title, SP, Priority, assignees, matched team(s), GitHub issue Type, Start date, Target date, Effort, rationale) in the report. A sprint planning run is not complete until Step 7 has been executed and verified, unless the user explicitly requested a read-only/velocity-only run.

## Output Style

Use compact markdown tables and issue references like `#123`. Include the numbers behind the decision so the user can audit it:

- Previous sprint points and average
- Effective capacity and ratio targets
- Story Type changes and rationale
- Planned/applied splits with parent SP before/after and child SP values
- Selected leaf items with type and points
- Actual User Value / Technical split
- Sprint Backlog priority review: every task's old -> new Priority, rationale, dependency/blocker notes
- Final Sprint Backlog order from highest to lowest priority with Priority and SP
- Sprint Backlog assignment review: every task's matched team(s), team relation/evidence, member logins, old -> new assignees, and any unmapped/over-limit blockers
- Sprint Backlog GitHub issue Type review: every task's old -> new GitHub issue Type (`Task`/`Bug`/`Feature` or live custom type), rationale, and blockers; clearly separate this from project `Story Type`
- Sprint Backlog scheduling review: sprint start/end, reserved Scrum ceremony dates (default first 1 day and last 3 days), available dates, and every task's old -> new `Start date`, `Target date`, and `Effort`, rationale, date-slot load, dependency check, and schedule blockers; include both Feature and Task issue types
- Final Sprint Backlog assignment with Priority, order, assignees, GitHub issue Type, Start date, Target date, and Effort
- Blockers, unestimated items, missing Story Types, unscheduled tasks, and parent tasks left in Release

Do not claim items were moved unless the post-mutation verification confirms both Status and sprint iteration. Do not claim a split is complete unless the parent's Story point is cleared and the children's SP sum matches the original parent SP. Do not claim Sprint Backlog priorities or order were updated without re-fetching and verifying the final Priority values and project item order. Do not claim team-based assignments were updated without verifying both issue assignees and the project Assignees field against the resolved team-member set. Do not claim GitHub issue Types were updated without verifying each issue's `issueType` against the repository's enabled issue types, and never confuse issue Type with project `Story Type`. Do not claim `Start date`, `Target date`, or `Effort` were updated without verifying every issue's `issueFieldValues`, confirming all dates are inside the sprint window and outside reserved Scrum ceremony dates. Do not claim a full sprint planning run is complete unless Step 7 has been executed and verified, or the user explicitly requested a read-only/velocity-only report.

## Example Requests

- `Sprint planning Sprint 4 را انجام بده` — calculate the plan, show a preview, and include the mandatory Sprint Backlog priority review, ordering, team-based assignment, GitHub issue Type proposal, and Start date/Target date/Effort schedule.
- `تسک‌های Release را بررسی کن، Story Type را درست کن و هر تسک بالای ۳ SP را بشکن` — run Story Type review and plan/apply splits, then prioritize/order/assign/type/schedule Sprint Backlog.
- `تسک‌های Sprint Backlog را اولویت‌بندی کن و از بالا به پایین بچین` — run Step 7 on existing Sprint Backlog items (show preview and wait for confirmation unless apply was explicitly requested).
- `تسک‌های Sprint Backlog را بر اساس تیم‌های GitHub assign کن` — run Step 1 discovery and Step 7e on existing Sprint Backlog items, using each task's labels/content and team relationship to resolve assignees.
- `فیلد Type تسک‌های Sprint Backlog را در GitHub پر کن` — run Step 1 discovery and Step 7f on existing Sprint Backlog items using the repository's enabled GitHub issue types.
- `تاریخ شروع، تاریخ پایان و Effort تسک‌های Sprint Backlog را بر اساس روزهای در دسترس پر کن` — run Step 1 discovery and Step 7g on all Sprint Backlog tasks (Task and Feature), excluding reserved Scrum days and filling Start date/Target date/Effort.
- `برای Sprint 5 با ظرفیت 30 SP و نسبت 80/20 برنامه بده` — use the override values.
- `پلن را تایید کردم، تسک‌ها را منتقل کن` — apply the approved preview and verify the board.
- `فقط گزارش velocity و میانگین را بده` — run steps 1–2 read-only without selecting, prioritizing, reassigning, typing, reordering, scheduling, or mutating items.
