# Workspace

Agreed agent workspace setup for this repository.

## Issue tracker

| Field | Value |
|-------|-------|
| Provider | jira |
| Mirror to markdown | true |
| Mirror path | docs/agents/ISSUES.md |

### Provider settings

#### jira
| Field | Value |
|-------|-------|
| Site | https://marcusknielsen.atlassian.net |
| Project key | SWD |
| Auth | Atlassian MCP (fallback: env JIRA_EMAIL + JIRA_API_TOKEN) |
| Override file | docs/agents/jira.md (optional) |

## Artifacts

| Artifact | Path |
|----------|------|
| Agents dir | docs/agents |
| Workspace | docs/agents/WORKSPACE.md |
| Continuity mirror | docs/agents/ISSUES.md |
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
| Branch pattern | `swd-<n>-<short-description>` |
| Open PR by default | true |
| Merge strategy | squash (from 28 Nov 2026; see the home repo decision) |
| Require `gh` for review/ship | true |

## Pipeline

| Field | Value |
|-------|-------|
| Skills | explore → (research/model) → define → implement → review-fix → ship; **or** bug → implement → review-fix → ship; **or** ship → iterate → review-fix → ship (+ summarise; `/review` = one-shot) |
| One-issue continuity | true |
| Tracker backend | resolved via provider above (`skills/tracker` when installed) |

## Notes

- Do not invent workspace defaults if this file is missing — re-run `/setup`.
- Cloud Agents may still need a `cursor/…` branch prefix for the hosting environment; map to `swd-<n>-…` in titles, PR text, and Jira links.
