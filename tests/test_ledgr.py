"""Ledgr's helper, on invented statements only (CLAUDE.md §2)."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from ledgr import overviews as ov
from ledgr.__main__ import main
from ledgr.reader import ConfigError, parse_amount, read_household

CONFIG = """
household:
  people: [Alex, Sam]
accounts:
  - id: a-current
    bank: Bank A
    owner: Alex
    currency: EUR
    folder: statements/a/current
    format: {date: Date, date_format: "%d-%m-%Y", amount: Amount, description: Text, decimal: ",", thousands: ".", delimiter: ";"}
  - id: a-savings
    bank: Bank A
    owner: Alex
    currency: EUR
    folder: statements/a/savings
    format: {date: Date, date_format: "%d-%m-%Y", amount: Amount, description: Text, decimal: ",", thousands: ".", delimiter: ";"}
  - id: b-inr
    bank: Bank B
    owner: Sam
    currency: INR
    folder: statements/b/inr
    format: {date: Value Date, date_format: "%d/%m/%Y", debit: Withdrawal, credit: Deposit, description: Narration}
"""


def _write(root: Path, folder: str, name: str, text: str) -> None:
    path = root / folder
    path.mkdir(parents=True, exist_ok=True)
    (path / name).write_text(text.strip() + "\n", encoding="utf-8")


@pytest.fixture
def home(tmp_path):
    (tmp_path / "household.yaml").write_text(CONFIG, encoding="utf-8")
    _write(tmp_path, "statements/a/current", "jan.csv", """
Date;Amount;Text
02-01-2026;2.500,00;Salary Example Employer
03-01-2026;-1.000,00;To own savings
05-01-2026;-84,10;Supermarket One
05-01-2026;-84,10;Supermarket One
20-01-2026;-150,00;To Pat Example
""")
    # overlaps jan.csv: its lines must not count twice; the repeated supermarket line stays twice
    _write(tmp_path, "statements/a/current", "jan-feb.csv", """
Date;Amount;Text
05-01-2026;-84,10;Supermarket One
05-01-2026;-84,10;Supermarket One
20-01-2026;-150,00;To Pat Example
03-02-2026;-0,10;Bank fee
14-02-2026;60,00;From Pat Example
""")
    _write(tmp_path, "statements/a/savings", "jan.csv", """
Date;Amount;Text
04-01-2026;1.000,00;From own current
""")
    _write(tmp_path, "statements/b/inr", "2026.csv", """
Value Date,Withdrawal,Deposit,Narration
10/01/2026,"7,317.40",,IMPS Pat Example
15/01/2026,,"7,250.00",UPI from Pat Example
""")
    return tmp_path


def test_amounts_are_exact_decimals():
    assert parse_amount("1.234,56", ",", ".") == Decimal("1234.56")
    assert parse_amount("(12.30)") == Decimal("-12.30")
    assert parse_amount("12.30-") == Decimal("-12.30")
    assert parse_amount("€ 0.10") + parse_amount("0.20") == Decimal("0.30")
    assert parse_amount("  ") is None
    with pytest.raises(ValueError):
        parse_amount("twelve")


def test_overlapping_files_count_a_line_once_but_keep_true_repeats(home):
    household = read_household(home / "household.yaml")
    current = [l for l in household.lines if l.account == "a-current"]
    assert len(current) == 7                      # 5 + 2 new; the repeat inside one file stays twice
    assert sum(1 for l in current if l.description == "Supermarket One") == 2
    assert household.problems == []


def test_debit_and_credit_columns_become_one_signed_amount(home):
    inr = [l for l in read_household(home / "household.yaml").lines if l.currency == "INR"]
    assert [l.amount for l in inr] == [Decimal("-7317.40"), Decimal("7250.00")]


def test_moves_between_own_accounts_are_neither_spending_nor_income(home):
    lines = read_household(home / "household.yaml").lines
    moves, near = ov.find_moves(lines)
    assert [(m.out.account, m.into.account, m.into.amount) for m in moves] == [("a-current", "a-savings", Decimal("1000.00"))]
    months, left_out = ov.monthly(lines)
    jan = next(m for m in months if m.month == "2026-01" and m.currency == "EUR")
    assert left_out == 2
    assert jan.money_in == Decimal("2500.00") and jan.money_out == Decimal("318.20")
    assert jan.left == Decimal("2181.80")
    assert jan.kept == Decimal("87.3")                       # 2,181.80 of 2,500.00
    feb = next(m for m in months if m.month == "2026-02" and m.currency == "EUR")
    assert feb.kept == Decimal("99.8")                       # 59.90 of 60.00
    assert ov.Month("2026-03", "EUR", money_out=Decimal("5")).kept is None   # nothing came in: no share, not 0%


def test_currencies_are_never_added_together(home):
    months, _ = ov.monthly(read_household(home / "household.yaml").lines)
    assert {m.currency for m in months} == {"EUR", "INR"}
    inr = next(m for m in months if m.currency == "INR")
    assert inr.money_out == Decimal("7317.40") and inr.money_in == Decimal("7250.00")


def test_one_person_has_a_running_balance_per_currency(home):
    rows = ov.person(read_household(home / "household.yaml").lines, ["pat example"])
    assert [r.balance for r in rows["EUR"]] == [Decimal("150.00"), Decimal("90.00")]
    assert [r.balance for r in rows["INR"]] == [Decimal("7317.40"), Decimal("67.40")]
    with pytest.raises(ValueError):
        ov.person([], ["  "])


def test_a_near_miss_is_shown_but_not_counted():
    from ledgr.reader import Line
    out = Line("x", date(2026, 3, 1), Decimal("-500"), "EUR", "out", "f")
    late = Line("y", date(2026, 3, 8), Decimal("500"), "EUR", "in", "f")
    moves, near = ov.find_moves([out, late])
    assert moves == [] and [(m.out, m.into) for m in near] == [(out, late)]


def test_the_command_line_writes_overviews_to_the_ignored_folder(home, capsys):
    config, out = home / "household.yaml", home / "overviews"
    assert main(["--config", str(config), "--out", str(out), "check"]) == 0
    assert main(["--config", str(config), "--out", str(out), "person", "Pat Example", "--excel"]) == 0
    written = sorted(p.name for p in out.iterdir())
    assert len(written) == 2 and written[0].startswith("person-")
    text = (out / written[0]).read_text() if written[0].endswith(".md") else (out / written[1]).read_text()
    assert "Basis:" in text and "67.40 INR" in text


def test_a_missing_or_broken_config_is_named(tmp_path):
    with pytest.raises(ConfigError):
        read_household(tmp_path / "household.yaml")
    (tmp_path / "household.yaml").write_text("accounts:\n  - {id: x, bank: B, currency: EUR, folder: s, format: {date: D, date_format: '%Y', description: T}}\n")
    with pytest.raises(ConfigError):
        read_household(tmp_path / "household.yaml")


def test_bank_text_cannot_become_a_formula_or_markup(tmp_path):
    """Whoever sends money writes its reference: it must stay text in Excel and in Markdown."""
    from openpyxl import load_workbook
    from ledgr.reader import Line
    hostile = Line("x", date(2026, 5, 1), Decimal("-1.00"), "EUR", '=HYPERLINK("http://evil.example","x")', "f")
    markup = Line("x", date(2026, 5, 2), Decimal("1.00"), "EUR", "Pat\n# Heading <img src=x> [link](http://a.example) | col", "f")
    rows = ov.person([hostile, markup], ["x", "pat"])
    ov.person_excel(rows, tmp_path / "p.xlsx")
    cell = load_workbook(tmp_path / "p.xlsx")["EUR"]["D2"]
    assert cell.data_type == "s" and cell.value.startswith("=HYPERLINK")       # stored as text, not a formula
    md = ov.person_markdown(rows, ["pat"], "Basis: test.")
    import re
    assert not re.search(r"(?<!\\)<img", md)                   # HTML escaped, never raw
    assert "\n# Heading" not in md and "](http://" not in md and "http://" not in md
    assert ov.text("a|b") == "a\\|b"
    for bare in ("www.evil.example", "pay@evil.example"):
        escaped = ov.text(bare)
        assert not re.search(r"(?<!\\)[.@]", escaped)          # every dot and @ escaped: nothing to autolink
    ov.table_excel({"T": (["Text"], [["=1+1"]])}, tmp_path / "t.xlsx")
    assert load_workbook(tmp_path / "t.xlsx")["T"]["A2"].data_type == "s"
