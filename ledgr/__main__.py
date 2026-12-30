"""python -m ledgr <check | monthly | moves | person> — see CLAUDE.md §7."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from ledgr import overviews as ov
from ledgr.reader import ConfigError, Household, read_household


def _basis(household: Household, since) -> str:
    lines = [l for l in household.lines if not since or l.on >= since]
    if not lines:
        return "Basis: no lines."
    accounts = sorted({l.account for l in lines})
    return (f"Basis: {len(lines)} lines from {len(accounts)} account{'s' if len(accounts) != 1 else ''} "
            f"({', '.join(accounts)}), {min(l.on for l in lines)} to {max(l.on for l in lines)}.")


def _write(out_dir: Path, topic: str, text: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{topic}-{date.today().isoformat()}.md"
    path.write_text(text + "\n", encoding="utf-8")
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="ledgr", description=__doc__)
    ap.add_argument("--config", type=Path, default=Path("household.yaml"))
    ap.add_argument("--out", type=Path, default=Path("overviews"))
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="is every account readable?")
    for name in ("monthly", "moves", "person"):
        p = sub.add_parser(name)
        p.add_argument("--since", type=date.fromisoformat)
        p.add_argument("--excel", action="store_true")
        if name == "person":
            p.add_argument("patterns", nargs="+")
    args = ap.parse_args(argv)

    try:
        household = read_household(args.config)
    except ConfigError as exc:
        print(f"household.yaml: {exc}", file=sys.stderr)
        return 2

    if args.command == "check":
        for account in household.accounts:
            mine = [l for l in household.lines if l.account == account.id]
            span = f"{min(l.on for l in mine)} to {max(l.on for l in mine)}" if mine else "no lines"
            print(f"{account.id:<28} {account.currency}  {len(mine):>6} lines  {span}")
        for problem in household.problems:
            print(f"! {problem}")
        return 1 if household.problems else 0

    since = args.since
    basis = _basis(household, since)
    if args.command == "monthly":
        months, left_out = ov.monthly(household.lines, since)
        path = _write(args.out, "monthly", ov.monthly_markdown(months, left_out, basis))
        if args.excel:
            ov.table_excel({m: (["Month", "Money in", "Money out", "Left over", "Share kept %", "Lines"],
                                [[r.month, r.money_in, r.money_out, r.left, r.kept, r.lines]
                                 for r in months if r.currency == m])
                            for m in sorted({r.currency for r in months})}, path.with_suffix(".xlsx"))
    elif args.command == "moves":
        lines = [l for l in household.lines if not since or l.on >= since]
        moves, near = ov.find_moves(lines)
        path = _write(args.out, "moves", ov.moves_markdown(moves, near, basis))
        if args.excel:
            ov.table_excel({"Moves": (["Date", "From", "To", "Amount", "Currency", "Days apart"],
                                      [[m.out.on, m.out.account, m.into.account, -m.out.amount, m.out.currency, m.days]
                                       for m in moves])}, path.with_suffix(".xlsx"))
    else:
        rows = ov.person(household.lines, args.patterns, since)
        path = _write(args.out, "person", ov.person_markdown(rows, args.patterns, basis))
        if args.excel and rows:
            ov.person_excel(rows, path.with_suffix(".xlsx"))
    print(path)
    for problem in household.problems:
        print(f"! {problem}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
