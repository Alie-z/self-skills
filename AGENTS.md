# Repository Instructions

## Scope

These instructions apply to every file under `/Users/meijuntao/.codex/skills`.

## Required Git Workflow

- Any future change in this directory must be committed to git before the task is considered complete.
- Before committing, run `git status --short` and inspect the staged diff.
- Never commit `.env`, local secrets, runtime caches, downloads, `.system/`, or `playwright/`.
- Keep commits focused and use concise messages such as `docs: update skill instructions` or `chore: ignore local artifacts`.

## Secrets

- Store real credentials only in `.env` or the user's shell environment.
- Commit `.env.example` with empty placeholders when new environment variables are introduced.
- Do not print real tokens, cookies, Authorization headers, or callback URLs in docs, tests, or final task summaries.
