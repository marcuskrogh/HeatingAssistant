# Workspace

Agreed agent workspace setup for this repository.

## Issue tracker

| Field | Value |
|-------|-------|
| Provider | linear |
| Mirror to markdown | false |

### Provider settings

#### linear
| Field | Value |
|-------|-------|
| Team key | PRO |
| Project | HeatingAssistant |
| Waiting status | Waiting For Marcus |
| API | Linear MCP or LINEAR_API_KEY |

## Artifacts

| Artifact | Path |
|----------|------|
| Agents dir | docs/agents |
| Workspace | docs/agents/WORKSPACE.md |
| Jira mirror (history) | docs/agents/ISSUES.md |
| Roadmap | docs/ROADMAP.md |
| Plan | docs/agents/PLAN-<slug>.md |
| Changelog | heating_assistant/CHANGELOG.md |
| Bug | docs/agents/BUG.md (when present) |
| Iterate | docs/agents/ITERATE.md (when present) |
| Model | docs/MODEL.md (when present) |
| Research | docs/RESEARCH.md (when present) |

## Delivery

| Field | Value |
|-------|-------|
| Base branch | main |
| Branch pattern | `pro-<n>-<short-description>` |
| Open PR by default | true, **as a draft** (agents never mark it ready or merge it) |
| Merge strategy | squash; Marcus merges |
| Require `gh` for review/ship | true |

Pull requests always stay drafts. An agent never marks a pull request ready for review and never merges it. Marcus merges. A HeatingAssistant issue is **Done** only after Marcus merges the pull request.

## Pipeline

| Field | Value |
|-------|-------|
| Skills | explore → (research/model) → define → implement → review-fix → ship; **or** bug → implement → review-fix → ship; **or** ship → iterate → review-fix → ship (+ summarise; `/review` = one-shot) |
| One-issue continuity | true |
| Tracker backend | resolved via provider above (`skills/tracker` when installed) |

## Notes

- Do not invent workspace defaults if this file is missing — re-run `/setup`.
- Tracker moved from Jira SWD to Linear PRO on 14 Dec 2026. Linear is the single tracker: workspace https://linear.app/krogh-projects, team PRO, project HeatingAssistant (P-PRO-2). Jira SWD is retired for new work: do not create or update SWD tickets. New work gets a PRO issue.
- Existing SWD keys and `docs/agents/ISSUES.md` stay as history. That file is not a live mirror. Do not add or update rows.
- Cloud hosts that need a `cursor/…` prefix keep it and put the PRO key in the title.
- Work that only Marcus can unblock uses the Linear state **Waiting For Marcus**.
