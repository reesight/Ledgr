# Ledgr

**A household's private money book, read and explained by your coding agent.**

Your statements stay on your computer. You open this folder with the AI coding agent you already use, and it —
guided by [`AGENTS.md`](AGENTS.md) — sets up your folders, reads your banks' statement files exactly, and writes
overviews in plain language: money in and out each month, moves between your own accounts, what you and one person
have sent each other, per currency.

No server. No database. No Docker. Python and your own files.

## Bring your own coding agent

Ledgr is instructions plus a small Python helper, so any coding agent that can read files and run Python can drive
it. **Claude Code is recommended** — Ledgr is built and tested with it, and it gets ready-made `/setup` and
`/overview` commands and sub-agents — but it is not required. Many agents read `AGENTS.md` on their own; with any
other, start by telling it to.

## Start

1. Open this folder in your editor or terminal with your coding agent.
2. Ask it to **set up Ledgr** — it follows [`playbooks/setup.md`](playbooks/setup.md): checks Python, creates the
   folders and writes your `household.yaml` with you. (Claude Code: `/setup`.)
3. Download each bank's statement as CSV into its folder under `statements/`.
4. Ask for an **overview** and say what you want to know — it follows
   [`playbooks/overview.md`](playbooks/overview.md). (Claude Code: `/overview`.)

You can also run the helper yourself:

```
python -m ledgr check
python -m ledgr monthly --since 2025-01-01
python -m ledgr moves
python -m ledgr person "a name as the bank writes it" --excel
```

## What your agent knows here

- **The goals** ([`AGENTS.md`](AGENTS.md) §4): spending, what you kept, budget against actual, money with people,
  FIRE arithmetic, portfolio and tax — each marked *works now* or *planned*, so nothing is pretended.
- **Experts** ([`agents/`](agents/)): a household finance analyst, a portfolio analyst and a statement reader. They
  explain and calculate; none of them gives financial advice.
- **A small maintenance team** ([`agents/`](agents/)): developer, quality checker, privacy reviewer and docs keeper, for
  changes to Ledgr itself.
- **A designer** ([`agents/`](agents/)): how overviews, tables and charts look and read, and the household's path
  through setup and questions — until Ledgr has a settled design of its own.

## What it holds to

- **Your data stays here.** `household.yaml`, `statements/` and `overviews/` are git-ignored and never leave this
  machine through Ledgr.
- **Exact money.** Decimal amounts, never floating point; every currency on its own, never added together.
- **Moves between your own accounts are not spending.** Both halves are matched before anything is called a move.
- **Nothing guessed silently.** What cannot be placed is reported with its count and total.

## Status

Version 0.1 — the brain (`AGENTS.md`, two playbooks, eight roles) and a small, tested statement reader. CSV statements
only. Planned: more banks' formats, PDF statements, filing lines into categories, budgets, and a local app.

## Licence

**All rights reserved for now** — see [`NOTICE`](NOTICE). A source-available licence (free to use with credit;
commercial use by arrangement) is being prepared. Until it is published, please ask before reusing this code.

---

*Designed by Ajay | Developed by Claude*
