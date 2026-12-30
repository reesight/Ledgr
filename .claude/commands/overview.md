---
description: Write an overview of the household's money from its own statements — per month, moves between own accounts, one person, or a question in their words.
argument-hint: "[what you want to know]"
---

# /overview

The household wants to understand something about its money. Read `CLAUDE.md` §3 (the money rules), §4 (goals — what works now) and §5
(how to write) before answering — every time.

## 1. Understand the question

If `$ARGUMENTS` says what they want, use it. Otherwise ask one question, offering the usual ones:
- **Each month** — money in, money out, left over, per currency
- **Moves between our accounts** — what moved where, and possible moves too far apart to be sure
- **One person** — what we sent them and what they sent us, with a running balance
- **Something else** — in their words

## 2. Check the ground first

Run `python -m ledgr check`. If an account has no lines, or its dates stop early, say so before the overview —
an overview over missing months must not look complete.

## 3. Produce it

Use the helper where it fits:

```
python -m ledgr monthly [--since YYYY-MM-DD] [--excel]
python -m ledgr moves [--since YYYY-MM-DD] [--excel]
python -m ledgr person "pattern" ["another pattern"…] [--since YYYY-MM-DD] [--excel]
```

For *one person*, first search the statements for the person's name and the ways their bank writes it (a short
form, an account reference, a payment ID), show the household what you found, and ask which patterns are theirs.
A pattern that also matches someone else is worse than a missing one.

For a question the helper does not answer, write a small script in `overviews/scratch/` that uses
`ledgr.reader.read_household()` — it already reads every account exactly — and keep to the money rules.

## 4. Write it up

- Save to `overviews/<topic>-<YYYY-MM-DD>.md` (the helper names its own files).
- In the conversation: the answer in one or two sentences, then the table, then what was left out and why.
- State the basis: accounts, date range, number of lines.
- Never commit anything under `overviews/`.
