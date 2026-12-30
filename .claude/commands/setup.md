---
description: Set up Ledgr on this machine — Python, the folder tree and household.yaml. No Docker, no database.
---

# /setup

Set up Ledgr for this household, step by step. Say what each step does before running it. Stop and ask when a
step needs the household's answer.

## 1. Python

- Check `python3 --version`. Ledgr needs **3.10 or newer**. If it is missing or older, tell the household how to
  install it for their system (python.org installer, or Homebrew on macOS, or the Microsoft Store on Windows) and stop.
- Create the environment and install the helper's needs:
  ```
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip
  ```
- Run `.venv/bin/python -m pytest -q` and report the pass line. A failure here is reported, not worked around.

## 2. The household

Ask, in one message:
1. Who is in the household (first names are enough)?
2. Which banks and accounts do you have, whose is each, and in which currency?

Copy `household.example.yaml` to `household.yaml` and fill it in from the answers. **`household.yaml` is
git-ignored; check that `git check-ignore household.yaml` confirms it before writing anything real into it.**

## 3. The folders

For every account, create `statements/<bank>/<account>/`. Tell the household: *download each bank's statement as
CSV and put it in that account's folder; overlapping files are fine — copies of the same line are counted once.*

## 4. The first file of each bank

When the first CSV lands in a folder:
- Read its first lines.
- Propose the `format:` block for that account (date column and format, amount column — or separate money-out and
  money-in columns — description column, decimal and thousands separators, rows to skip, encoding).
- Ask before saving it.
- Run `python -m ledgr check` and report, per account: lines read, first and last date, any file it could not read.

## 5. Done

Say what is set up and suggest a first `/overview`. Do not create overviews the household did not ask for.
