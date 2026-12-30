"""The overviews — each a pure function over ``Line`` records, then written as Markdown (and optionally Excel).

The money rules from CLAUDE.md hold here: decimals only, every currency on its own, moves between the household's
own accounts are neither spending nor income, and nothing is placed by guess.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from ledgr.reader import Line

ZERO = Decimal("0")


def money(amount: Decimal, currency: str) -> str:
    return f"{amount:,.2f} {currency}"


# ── moves between own accounts ─────────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Move:
    out: Line
    into: Line

    @property
    def days(self) -> int:
        return abs((self.into.on - self.out.on).days)


def find_moves(lines: Sequence[Line], days: int = 3, near: int = 10) -> Tuple[List[Move], List[Move]]:
    """Pair money leaving one own account with the same amount arriving in another, same currency.

    Returns (moves, near_misses): a move is at most ``days`` apart; a near miss is a possible pair further apart, up
    to ``near`` days — shown for the household to judge, never counted as a move. Each line is used once; the closest
    date wins."""
    outs = sorted((l for l in lines if l.amount < 0), key=lambda l: l.on)
    ins = [l for l in lines if l.amount > 0]
    used: set = set()
    moves: List[Move] = []
    for o in outs:
        best: Optional[Tuple[int, int]] = None
        for n, i in enumerate(ins):
            if n in used or i.account == o.account or i.currency != o.currency or i.amount != -o.amount:
                continue
            gap = abs((i.on - o.on).days)
            if gap <= days and (best is None or gap < best[0]):
                best = (gap, n)
        if best is not None:
            used.add(best[1])
            moves.append(Move(o, ins[best[1]]))
    paired = {id(m.out) for m in moves} | {id(m.into) for m in moves}
    near_misses = [Move(o, i) for o in outs if id(o) not in paired
                   for i in ins if id(i) not in paired and i.account != o.account and i.currency == o.currency
                   and i.amount == -o.amount and days < abs((i.on - o.on).days) <= near]
    return moves, near_misses


# ── each month ─────────────────────────────────────────────────────────────────────────────────────────────────

@dataclass
class Month:
    month: str
    currency: str
    money_in: Decimal = ZERO
    money_out: Decimal = ZERO
    lines: int = 0

    @property
    def left(self) -> Decimal:
        return self.money_in - self.money_out

    @property
    def kept(self) -> Optional[Decimal]:
        """The share of money in that was kept, in percent (one decimal); None when nothing came in."""
        if self.money_in <= 0:
            return None
        return (self.left / self.money_in * 100).quantize(Decimal("0.1"))


def monthly(lines: Sequence[Line], since: Optional[date] = None) -> Tuple[List[Month], int]:
    """Money in and out per month and currency, moves between own accounts left out.
    Returns (months, number of lines left out as moves)."""
    moves, _ = find_moves(lines)
    moved = {id(m.out) for m in moves} | {id(m.into) for m in moves}
    table: Dict[Tuple[str, str], Month] = {}
    for line in lines:
        if id(line) in moved or (since and line.on < since):
            continue
        key = (line.on.strftime("%Y-%m"), line.currency)
        row = table.setdefault(key, Month(*key))
        row.lines += 1
        if line.amount > 0:
            row.money_in += line.amount
        else:
            row.money_out += -line.amount
    left_out = sum(1 for l in lines if id(l) in moved and not (since and l.on < since))
    return sorted(table.values(), key=lambda m: (m.currency, m.month)), left_out


# ── one person ─────────────────────────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class PersonRow:
    line: Line
    sent: Decimal
    received: Decimal
    balance: Decimal                  # sent − received so far, in this currency


def person(lines: Sequence[Line], patterns: Iterable[str], since: Optional[date] = None) -> Dict[str, List[PersonRow]]:
    """Every line whose description contains one of ``patterns`` (any case), per currency, with a running balance:
    positive = the household has sent more than it received."""
    wanted = [p.casefold() for p in patterns if p.strip()]
    if not wanted:
        raise ValueError("give at least one pattern")
    out: Dict[str, List[PersonRow]] = defaultdict(list)
    balance: Dict[str, Decimal] = defaultdict(lambda: ZERO)
    for line in sorted(lines, key=lambda l: (l.on, l.amount)):
        if since and line.on < since:
            continue
        if not any(p in line.description.casefold() for p in wanted):
            continue
        sent = -line.amount if line.amount < 0 else ZERO
        received = line.amount if line.amount > 0 else ZERO
        balance[line.currency] += sent - received
        out[line.currency].append(PersonRow(line, sent, received, balance[line.currency]))
    return dict(out)


# ── writing ────────────────────────────────────────────────────────────────────────────────────────────────────

_MARKDOWN = str.maketrans({c: "\\" + c for c in "\\`*_[]()!<>|#"})


def text(value: str) -> str:
    """Bank text as safe Markdown: whoever sends money chooses its reference, so it is never trusted. Line breaks
    collapse to spaces, Markdown and HTML characters are escaped, and a link cannot become clickable."""
    flat = " ".join(str(value).split())
    safe = flat.translate(_MARKDOWN).replace("&", "&amp;").replace("://", ":\\/\\/")
    return safe.replace(".", "\\.").replace("@", "\\@")      # no autolink from `www.x.y` or `a@x.y` either


def _cell_text(cell, value) -> None:
    """Write text that came from a statement as plain text, never as a formula (a reference starting with `=`)."""
    cell.value = value
    cell.data_type = "s"


def _table(header: List[str], rows: List[List[str]]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out)


def _share(kept: Optional[Decimal]) -> str:
    return "—" if kept is None else f"{kept}%"


def monthly_markdown(months: List[Month], left_out: int, basis: str) -> str:
    parts = ["# Each month — money in, money out, left over", "", basis, "",
             f"Moves between your own accounts are left out ({left_out} lines): they are neither spending nor income.", ""]
    for currency in sorted({m.currency for m in months}):
        rows = [m for m in months if m.currency == currency]
        total_in = sum((m.money_in for m in rows), ZERO)
        total_out = sum((m.money_out for m in rows), ZERO)
        parts += [f"## {currency}", "", _table(
            ["Month", "Money in", "Money out", "Left over", "Share kept", "Lines"],
            [[m.month, money(m.money_in, currency), money(m.money_out, currency), money(m.left, currency),
              _share(m.kept), str(m.lines)] for m in rows]
            + [["**Total**", money(total_in, currency), money(total_out, currency), money(total_in - total_out, currency),
                _share(Month("", currency, total_in, total_out).kept), str(sum(m.lines for m in rows))]]), ""]
    return "\n".join(parts)


def moves_markdown(moves: List[Move], near: List[Move], basis: str) -> str:
    rows = [[m.out.on.isoformat(), text(m.out.account), text(m.into.account), money(-m.out.amount, m.out.currency), str(m.days)]
            for m in moves]
    parts = ["# Moves between your own accounts", "", basis, "",
             f"{len(moves)} moves found: the same amount left one of your accounts and arrived in another within 3 days.", "",
             _table(["Date", "From", "To", "Amount", "Days apart"], rows), ""]
    if near:
        parts += ["## Possible moves, too far apart to be sure", "",
                  "Same amount, two of your accounts, but more than 3 days apart. Not counted as moves.", "",
                  _table(["Out on", "From", "In on", "To", "Amount"],
                         [[m.out.on.isoformat(), text(m.out.account), m.into.on.isoformat(), text(m.into.account),
                           money(-m.out.amount, m.out.currency)] for m in near]), ""]
    return "\n".join(parts)


def person_markdown(rows: Dict[str, List[PersonRow]], patterns: Sequence[str], basis: str) -> str:
    parts = ["# Money with one person", "", basis, "",
             "Lines whose bank text contains: " + ", ".join(text(p) for p in patterns) + ".",
             "*Balance* = what you sent minus what you received so far; above zero means you sent more.", ""]
    if not rows:
        return "\n".join(parts + ["No line matched."])
    for currency, items in sorted(rows.items()):
        sent = sum((r.sent for r in items), ZERO)
        received = sum((r.received for r in items), ZERO)
        parts += [f"## {currency}", "", _table(
            ["#", "Date", "Account", "Bank text", "Sent", "Received", "Balance"],
            [[str(n), r.line.on.isoformat(), text(r.line.account), text(r.line.description),
              money(r.sent, currency) if r.sent else "", money(r.received, currency) if r.received else "",
              money(r.balance, currency)] for n, r in enumerate(items, 1)]
            + [["", "", "", "**Total**", money(sent, currency), money(received, currency), money(sent - received, currency)]]), ""]
    return "\n".join(parts)


def person_excel(rows: Dict[str, List[PersonRow]], path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    book = Workbook()
    book.remove(book.active)
    for currency, items in sorted(rows.items()):
        sheet = book.create_sheet(currency)
        sheet.append(["#", "Date", "Account", "Bank text", "Sent", "Received", "Balance"])
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        for n, r in enumerate(items, 1):
            row = n + 1
            balance = f"=N(E{row})-N(F{row})" if n == 1 else f"=G{row - 1}+N(E{row})-N(F{row})"
            sheet.append([n, r.line.on, None, None, r.sent or None, r.received or None, balance])   # Decimal, never float
            _cell_text(sheet.cell(row=row, column=3), r.line.account)
            _cell_text(sheet.cell(row=row, column=4), r.line.description)
        last = len(items) + 1
        sheet.append([None, None, None, "Total", f"=SUM(E2:E{last})", f"=SUM(F2:F{last})", f"=E{last + 1}-F{last + 1}"])
        for row in sheet.iter_rows(min_row=2):
            row[1].number_format = "yyyy-mm-dd"
            for cell in row[4:7]:
                cell.number_format = "#,##0.00"
        for column, width in zip("ABCDEFG", (5, 12, 18, 70, 14, 14, 14)):
            sheet.column_dimensions[column].width = width
    book.save(path)


def table_excel(sheets: Dict[str, Tuple[List[str], List[list]]], path) -> None:
    """One sheet per entry: a header row, then the rows as given (Decimal amounts stay Decimal)."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    book = Workbook()
    book.remove(book.active)
    for name, (header, rows) in sheets.items():
        sheet = book.create_sheet(name[:31])
        sheet.append(header)
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        for row in rows:
            sheet.append([None if isinstance(v, str) else v for v in row])
            for column, v in enumerate(row, 1):
                if isinstance(v, str):
                    _cell_text(sheet.cell(row=sheet.max_row, column=column), v)
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                if isinstance(cell.value, Decimal):
                    cell.number_format = "#,##0.00"
                elif isinstance(cell.value, date):
                    cell.number_format = "yyyy-mm-dd"
    book.save(path)
