# Agent Coordination State

This directory separates tracked coordination policy from untracked live state.

| Path | Purpose | Tracked |
|---|---|---|
| `ownership.toml` | Stable module boundaries | Yes |
| `tasks/` | One task specification per file | Yes |
| `templates/` | Templates for tasks and handoffs | Yes |
| `handoffs/` | Completed agent handoffs | Yes |
| `claims/` | Active atomic path claims | No |
| `history/` | Released claim metadata | No |
| `completions/` | Shared completed-task markers; blocks stale worktrees | No |

After Git exists, live state moves under `<git-common-dir>/malena-coordination/`
so all worktrees share it. Use `./bin/agent`; never edit live state manually.
