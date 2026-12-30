"""Read the household's statement files exactly.

Every account in ``household.yaml`` names a folder of CSV files and says how its bank writes them (the ``format``
block). This module turns those files into ``Line`` records:

* amounts are ``Decimal`` — never float — parsed with the bank's own decimal and thousands separators;
* every line keeps its currency; nothing here converts or adds currencies;
* the same line appearing in two overlapping files is kept once, while a line that genuinely occurs twice in one
  file is kept twice (the count per file is what decides).
"""

from __future__ import annotations

import csv
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import yaml


class ConfigError(ValueError):
    """household.yaml is missing something the reader needs."""


@dataclass(frozen=True)
class Format:
    date: str
    date_format: str
    description: str
    amount: Optional[str] = None      # one signed column …
    debit: Optional[str] = None       # … or money out and money in in two columns
    credit: Optional[str] = None
    decimal: str = "."
    thousands: str = ","
    delimiter: str = ","
    skip_rows: int = 0
    encoding: str = "utf-8-sig"

    def __post_init__(self):
        if not self.amount and not (self.debit and self.credit):
            raise ConfigError("a format needs `amount`, or both `debit` and `credit`")


@dataclass(frozen=True)
class Account:
    id: str
    bank: str
    owner: str
    currency: str
    folder: Path
    format: Format


@dataclass(frozen=True)
class Line:
    account: str
    on: date
    amount: Decimal                   # negative = money out of the account
    currency: str
    description: str
    source: str                       # file name it was read from

    @property
    def key(self) -> Tuple:
        return (self.account, self.on, self.amount, self.description)


@dataclass
class Household:
    people: List[str]
    accounts: List[Account]
    lines: List[Line] = field(default_factory=list)
    problems: List[str] = field(default_factory=list)

    def account(self, account_id: str) -> Account:
        return next(a for a in self.accounts if a.id == account_id)


def parse_amount(text: str, decimal: str = ".", thousands: str = ",") -> Optional[Decimal]:
    """'1.234,56' with decimal=',' → Decimal('1234.56'). Blank → None. Brackets and a trailing minus mean negative."""
    raw = (text or "").strip().replace(" ", "").replace(" ", "")
    if not raw:
        return None
    negative = False
    if raw.startswith("(") and raw.endswith(")"):
        negative, raw = True, raw[1:-1]
    if raw.endswith("-"):
        negative, raw = True, raw[:-1]
    for symbol in "€$£₹":
        raw = raw.replace(symbol, "")
    if thousands:
        raw = raw.replace(thousands, "")
    if decimal != ".":
        raw = raw.replace(decimal, ".")
    try:
        value = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError(f"not an amount: {text!r}") from exc
    return -value if negative else value


def load_config(path: Path) -> Household:
    path = Path(path)
    if not path.exists():
        raise ConfigError(f"{path} not found — follow playbooks/setup.md, or copy household.example.yaml")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    base = path.parent
    accounts = []
    for raw in data.get("accounts") or []:
        try:
            fmt = Format(**raw["format"])
            accounts.append(Account(id=raw["id"], bank=raw["bank"], owner=raw.get("owner", ""),
                                    currency=raw["currency"].upper(), folder=base / raw["folder"], format=fmt))
        except KeyError as exc:
            raise ConfigError(f"account {raw.get('id', '?')}: missing {exc}") from exc
        except TypeError as exc:
            raise ConfigError(f"account {raw.get('id', '?')}: {exc}") from exc
    ids = [a.id for a in accounts]
    if len(ids) != len(set(ids)):
        raise ConfigError("two accounts share an id")
    return Household(people=list((data.get("household") or {}).get("people") or []), accounts=accounts)


def read_file(account: Account, path: Path) -> List[Line]:
    fmt = account.format
    out = []
    with open(path, newline="", encoding=fmt.encoding) as handle:
        for _ in range(fmt.skip_rows):
            next(handle, None)
        for number, row in enumerate(csv.DictReader(handle, delimiter=fmt.delimiter), start=fmt.skip_rows + 2):
            if not any((v or "").strip() for v in row.values()):
                continue
            try:
                on = datetime.strptime(row[fmt.date].strip(), fmt.date_format).date()
                if fmt.amount:
                    amount = parse_amount(row[fmt.amount], fmt.decimal, fmt.thousands)
                else:
                    out_ = parse_amount(row[fmt.debit], fmt.decimal, fmt.thousands) or Decimal("0")
                    in_ = parse_amount(row[fmt.credit], fmt.decimal, fmt.thousands) or Decimal("0")
                    amount = in_ - abs(out_)
            except (KeyError, ValueError) as exc:
                raise ValueError(f"{path.name} line {number}: {exc}") from exc
            if amount is None:
                continue
            out.append(Line(account.id, on, amount, account.currency, (row[fmt.description] or "").strip(), path.name))
    return out


def merge(files: Iterable[List[Line]]) -> List[Line]:
    """Overlapping files → each line once; a line repeated inside one file keeps its repeats."""
    best: Counter = Counter()
    sample: Dict[Tuple, Line] = {}
    for lines in files:
        counts = Counter(line.key for line in lines)
        for key, n in counts.items():
            if n > best[key]:
                best[key] = n
        for line in lines:
            sample.setdefault(line.key, line)
    merged = [sample[key] for key, n in best.items() for _ in range(n)]
    return sorted(merged, key=lambda l: (l.on, l.account, l.amount))


def read_household(config: Path = Path("household.yaml")) -> Household:
    household = load_config(config)
    for account in household.accounts:
        files = sorted(account.folder.glob("*.csv")) if account.folder.exists() else []
        if not files:
            household.problems.append(f"{account.id}: no CSV files in {account.folder}")
            continue
        read = []
        for path in files:
            try:
                read.append(read_file(account, path))
            except (ValueError, UnicodeDecodeError) as exc:
                household.problems.append(f"{account.id}: {exc}")
        household.lines.extend(merge(read))
    household.lines.sort(key=lambda l: (l.on, l.account, l.amount))
    return household
