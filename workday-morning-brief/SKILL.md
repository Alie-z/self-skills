---
name: workday-morning-brief
description: Generate and send a Chinese pre-work morning briefing that combines Wave calendar data, TAPD todo data, curated public tech/news research, and Wave delivery verification. Use this skill whenever the user asks for a morning briefing, workday daily brief, scheduled Chinese digest, or wants a Codex automation to send such a report through Wave-CLI. This skill is especially appropriate for recurring automations because it keeps the automation prompt short while moving private-data fetch and Wave send/verify steps into stable helper scripts.
---

# Workday Morning Brief

This skill packages the user's established morning-brief workflow into a mixed-mode execution:

- private data comes from helper scripts
- public research stays with the model
- delivery and verification go through a helper script

## Defaults

- Time zone: `Asia/Shanghai`
- Default recipient: `juntao.mei`
- Default tenant: `mihoyo`
- Global skill root: `$HOME/.codex/skills/workday-morning-brief`

## Personal Wave auth recovery

This automation is expected to run on the user's local desktop environment. If
`wave-cli personal --tenant mihoyo auth status` reports `expired`, or a send
step fails with `MCP 授权已过期`, use the local browser auth entrypoint before
retrying the affected step:

```bash
wave-cli personal auth login --tenant mihoyo
```

After login completes, re-check:

```bash
wave-cli personal --tenant mihoyo auth status
```

Do not treat an expired personal auth token as a TAPD failure. In a non-browser
or headless runner where `auth login` cannot complete, stop the send path and
report the Wave personal auth expiry clearly.

## Required setup

Run these first:

```bash
export PATH="$HOME/.local/bin:$PATH"
export CODEX_HOME="${CODEX_HOME:-$HOME/.codex}"
export TODAY="${TODAY:-$(TZ=Asia/Shanghai date +%F)}"
export BRIEF_SKILL_ROOT="${BRIEF_SKILL_ROOT:-$CODEX_HOME/skills/workday-morning-brief}"
export BRIEF_STATE_DIR="${BRIEF_STATE_DIR:-$CODEX_HOME/automations/automation/runtime}"
```

## What the scripts own

- `scripts/fetch_calendar.py`
  - checks `wave-cli personal --tenant mihoyo auth status`
  - fetches today's calendar events
  - returns concise JSON only
- `scripts/fetch_tapd.py`
  - reads `TAPD_ACCESS_TOKEN` only from the environment
  - calls TAPD official read-only APIs
  - returns concise JSON plus ranked tasks
- `scripts/send_brief.py`
  - validates the Markdown file is non-empty
  - performs Wave `search-users`, `dry-run`, actual send, and `batch-get-message-details`
  - returns send/verify JSON only
- `scripts/preflight.py`
  - verifies the run is in a usable local environment before private data fetches
  - checks `wave-cli`, runtime directory writability, and DNS for TAPD/Wave hosts
  - returns sanitized JSON only and never prints tokens

Do not re-implement these steps inline unless a script is broken and you need a temporary recovery path.

## Workflow

### 0. Verify local runtime

Run this before fetching private data:

```bash
python3 "$BRIEF_SKILL_ROOT/scripts/preflight.py" > "$BRIEF_STATE_DIR/workday_morning_preflight_${TODAY}.json"
```

If this exits non-zero because DNS, runtime write permission, or `wave-cli` is unavailable, stop the send path and report that the automation runner is not in a usable local/full-access environment. Do not misreport this as a TAPD task problem or Wave message problem.

### 1. Fetch private data

Run:

```bash
mkdir -p "$BRIEF_STATE_DIR" 2>/dev/null || true
python3 "$BRIEF_SKILL_ROOT/scripts/fetch_calendar.py" > "$BRIEF_STATE_DIR/workday_morning_calendar_${TODAY}.json"
python3 "$BRIEF_SKILL_ROOT/scripts/fetch_tapd.py" > "$BRIEF_STATE_DIR/workday_morning_tapd_${TODAY}.json"
```

Use the JSON summaries from those files. Do not paste raw private payloads into the final brief.

### 2. Research public information

Use web research and cross-check important items.

Prioritize:

- official product blogs and docs
- GitHub repo pages
- GitHub Trending or OSS Insight weekly/trending pages
- browser vendor blogs
- framework official blogs
- frontend + AI integration sources: AI UI component libraries, Vercel AI SDK / AI SDK docs, Vue/React/Next.js AI examples, shadcn-based AI component registries, MCP/tool-use UI patterns
- major news wires or similarly authoritative outlets

If a point is not confirmed, state that it is unconfirmed or the metric is an explained fallback.

### 3. Draft the briefing

Follow `references/brief-template.md` exactly for structure and tone.

Hard requirements:

- Chinese only
- concise, high-value, fast to scan
- use the Wave-friendly layout from the template: one title, numbered `##` sections, short blocks, compact lists
- distinguish facts, judgment, and actions with labels such as `状态`、`概览`、`判断`、`建议`、`影响`, not `内容` / `判断/影响/建议` bullet pairs
- include the `前端 × AI 新技术` module from the template; prioritize practical frontend-facing technologies such as `ai-elements-vue`, Vercel `AI SDK`, AI Elements, model/tool streaming UI, structured output UI, citations, reasoning/tool-call displays, workflow canvas, and agent debugging UX
- keep the final `优先行动` to at most 3 items
- avoid dense Markdown: no `###` headings, no raw long URLs, no large paragraph lists, no source pile-up in one sentence
- do not include raw JSON, command logs, tokens, Authorization headers, cookies, or callback URLs

### 4. Write the final Markdown to disk

Always write the final body to:

```bash
BRIEF_FILE="$BRIEF_STATE_DIR/morning_brief_${TODAY}_juntao.md"
```

Use a normal file write from the shell or Python, then verify:

```bash
test -s "$BRIEF_FILE"
```

### 5. Send and verify

Run:

```bash
python3 "$BRIEF_SKILL_ROOT/scripts/send_brief.py" \
  --brief-file "$BRIEF_FILE" \
  --state-dir "$BRIEF_STATE_DIR" \
  --target juntao.mei \
  --target-type user_id
```

The script performs `search-users`, `dry-run`, send, and `batch-get-message-details`.

### 6. Final response format

For automation runs, return only:

- `发送状态`
- `msg_id`
- `是否通过 batch-get-message-details 验证`
- `私有数据获取失败原因摘要`

Do not return the full briefing body in the final automation response.

## Failure handling

- Calendar unavailable: the brief must say `未获得日历权限/未获取到日程`
- TAPD unavailable: the brief must say `未获取到` and include the reason
- Public-source uncertainty: skip the claim or label it as uncertain
- Dry-run failure: stop before send and report the failure
- Send failure: do not claim sent
- Personal Wave auth expired: run `wave-cli personal auth login --tenant mihoyo`
  in the local desktop environment, then retry `scripts/send_brief.py`
- Verify failure with a valid `msg_id`: report `已返回 msg_id，但验证未通过`

## References

- Brief structure and writing constraints: `references/brief-template.md`
