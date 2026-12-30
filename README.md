# Ledgr

**A household's private money book, read and explained by Claude.**

Your statements stay on your computer. You open this folder in VS Code with Claude Code, and Claude — guided by
[`CLAUDE.md`](CLAUDE.md) — sets up your folders, reads your banks' statement files exactly, and writes overviews
in plain language: money in and out each month, moves between your own accounts, what you and one person have sent
each other, per currency.

No server. No database. No Docker. Python and your own files.

## Start

1. Install [Claude Code](https://claude.com/claude-code) and open this folder in VS Code (or a terminal).
2. Type **`/setup`**. Claude checks Python, creates the folders and writes your `household.yaml` with you.
3. Download each bank's statement as CSV into its folder under `statements/`.
4. Type **`/overview`** and say what you want to know.

You can also run the helper yourself:

```
python -m ledgr check
python -m ledgr monthly --since 2025-01-01
python -m ledgr moves
python -m ledgr person "a name as the bank writes it" --excel
```

## What Claude knows here

- **The goals** ([`CLAUDE.md`](CLAUDE.md) §4): spending, what you kept, budget against actual, money with people,
  FIRE arithmetic, portfolio and tax — each marked *works now* or *planned*, so nothing is pretended.
- **Experts** (`.claude/agents/`): a household finance analyst, a portfolio analyst and a statement reader. They
  explain and calculate; none of them gives financial advice.
- **A small maintenance team** (`.claude/agents/`): developer, quality checker, privacy reviewer and docs keeper, for
  changes to Ledgr itself.

## What it holds to

- **Your data stays here.** `household.yaml`, `statements/` and `overviews/` are git-ignored and never leave this
  machine through Ledgr.
- **Exact money.** Decimal amounts, never floating point; every currency on its own, never added together.
- **Moves between your own accounts are not spending.** Both halves are matched before anything is called a move.
- **Nothing guessed silently.** What cannot be placed is reported with its count and total.

## Status

Version 0.1 — the brain (`CLAUDE.md`, two commands, seven agents) and a small, tested statement reader. CSV statements
only. Planned: more banks' formats, PDF statements, filing lines into categories, budgets, and a local app.

## Licence

**All rights reserved for now** — see [`NOTICE`](NOTICE). A source-available licence (free to use with credit;
commercial use by arrangement) is being prepared. Until it is published, please ask before reusing this code.

---

*Designed by Ajay | Developed by Claude*
