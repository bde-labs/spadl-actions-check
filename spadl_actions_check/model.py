import csv
import io
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from .rules import MAX_BYTES, parse_decimal, parse_uint

Finding = Tuple[int, str, str]
Row = Dict[str, Any]
Entry = Tuple[List[Finding], Optional[Row]]

UINT_COLUMNS = ("game_id", "action_id", "period_id", "team_id", "player_id", "bodypart_id", "type_id", "result_id")
DECIMAL_COLUMNS = ("time_seconds", "start_x", "start_y", "end_x", "end_y")
REQUIRED = ("game_id", "original_event_id", "action_id", "period_id", "time_seconds", "team_id", "player_id",
            "start_x", "start_y", "end_x", "end_y", "bodypart_id", "type_id", "result_id")
OPTIONAL = ("bodypart_name", "type_name", "result_name")


class InputError(Exception):
    pass


def header_findings(header: List[str]) -> Tuple[List[Finding], bool]:
    """Return the header findings and whether the rows can still be read (all required columns, none repeated)."""
    out: List[Finding] = []
    usable = True
    seen: List[str] = []
    for i, name in enumerate(header, 1):
        if name not in REQUIRED and name not in OPTIONAL:
            out.append((0, "columns", "header column %d is not a column of the SPADL schema" % i))
        elif name in seen:
            out.append((0, "columns", "header column %d repeats an earlier column" % i))
            usable = False
        seen.append(name)
    for name in REQUIRED:
        if name not in seen:
            out.append((0, "columns", "the required column %s is missing" % name))
            usable = False
    return out, usable


def convert(number: int, raw: Dict[str, str]) -> Entry:
    problems: List[Finding] = []
    row: Row = {"original_event_id": raw["original_event_id"]}
    for name in UINT_COLUMNS:
        value = parse_uint(raw[name])
        if value is None:
            problems.append((number, "columns", "%s cannot be read as a whole number" % name))
        row[name] = value
    for name in DECIMAL_COLUMNS:
        number_value: Optional[Decimal] = parse_decimal(raw[name])
        if number_value is None:
            problems.append((number, "columns", "%s cannot be read as a plain decimal number" % name))
        row[name] = number_value
    for name in OPTIONAL:
        if name in raw:
            row[name] = raw[name]
    return problems, (None if problems else row)


def load(data: bytes) -> Tuple[List[Finding], List[Entry]]:
    """Read the CSV bytes into header findings and one entry per data row, or raise InputError."""
    if len(data) > MAX_BYTES:
        raise InputError("the file is larger than 1,000,000 bytes")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise InputError("the file is not UTF-8")
    try:
        lines = list(csv.reader(io.StringIO(text, newline="")))
    except csv.Error:
        raise InputError("the file is not readable CSV")
    if not lines:
        raise InputError("the file is empty")
    if len(lines) < 2:
        raise InputError("the file has no data rows")
    header = lines[0]
    found, usable = header_findings(header)
    entries: List[Entry] = []
    for number, fields in enumerate(lines[1:], 1):
        if not usable:
            entries.append(([], None))
        elif len(fields) != len(header):
            entries.append(([(number, "columns", "the row has %d fields, expected %d" % (len(fields), len(header)))], None))
        else:
            entries.append(convert(number, dict(zip(header, fields))))
    return found, entries
