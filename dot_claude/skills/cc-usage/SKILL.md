---
name: cc-usage
description: Check Claude subscription quota (5h / weekly / per-model windows) and this session's context use with the `cc-usage` CLI. Run it before costly work — launching a workflow, fanning out several subagents or forks, long loops, big batch jobs — and whenever a `[cc-usage]` hook note appears or the user asks how much quota is left.
---

# cc-usage

`cc-usage` prints quota and context for the current session; `cc-usage --json` gives the same as data.

```
5h          68%  resets 12-13 07:40 (in 4h18m)  +6.0%/h, ~94% at reset
7d          87%  resets 12-18 00:00 (in 4d20h)
context      9%  90k / 1000k tokens
cost       $1.31 (API-equivalent, this session)
```

- **5h / 7d / `<model> 7d`** are account-wide, shared by every Claude Code session and by Quota Steward jobs. The `+x%/h` burn rate appears after about 10 minutes of history and projects usage at reset.
- **context** and **cost** are this session only. Cost is the API-equivalent price, not money spent on the subscription.
- The hook adds a `[cc-usage]` note once per threshold crossed (5h 80/90/95%, 7d 90/95%, per-model 90/95%, context 70/85%). It is otherwise silent.

## Using it

- Before a workflow or a fan-out of agents, check the 5h headroom and burn rate. If the work would likely hit 100% before reset, tell the user and propose a smaller scope, a later start, or Quota Steward. Do not quietly shrink the work.
- When the weekly window is high (above ~90%), mention it before starting anything large, even if the 5h window looks fine.
- When context is high, prefer delegating reading-heavy work to subagents over loading more into this session.

## How it works

The statusline command is `cc-usage tap | <claude-hud>`. On each refresh the tap saves the JSON Claude Code gives the statusline to `~/.claude/usage/sessions/<session_id>.json`. Each session's `rate_limits` is what that session's last API response said, so idle sessions hold old numbers. The CLI takes the max over sessions for the latest unexpired window, because usage only grows within a window. `history.jsonl` logs a line each time a session receives new limit numbers.

The source lives in chezmoi (`dot_local/bin/executable_cc-usage`), with the statusline and hook entries in `dot_claude/settings.json.tmpl`. Threshold overrides: `CC_USAGE_5H_LEVELS`, `CC_USAGE_7D_LEVELS`, `CC_USAGE_MODEL_LEVELS`, `CC_USAGE_CONTEXT_LEVELS` (comma-separated percentages).
