from typing import Dict, List, Optional

from .model import Entry, Finding, Row
from .rules import (ACTIONTYPES, BODYPARTS, DRIBBLE, FIELD_LENGTH, FIELD_WIDTH, FOOT, MAX_PERIOD, MIN_PERIOD,
                    RESULT_TYPES, RESULTS, SUCCESS)

NOTE = "note: format rules from the socceraction code at commit 27e7b50, not its prose docs; a valid table can still be wrong football data"
NAME_COLUMNS = (("bodypart_id", "bodypart_name", BODYPARTS), ("type_id", "type_name", ACTIONTYPES), ("result_id", "result_name", RESULTS))


def range_findings(n: int, row: Row) -> List[Finding]:
    out: List[Finding] = []
    rule = "ranges-and-codes"
    if not MIN_PERIOD <= row["period_id"] <= MAX_PERIOD:
        out.append((n, rule, "period_id must be from 1 to 5"))
    if row["time_seconds"] < 0:
        out.append((n, rule, "time_seconds must be at least 0"))
    for name in ("start_x", "end_x"):
        if not 0 <= row[name] <= FIELD_LENGTH:
            out.append((n, rule, "%s must be from 0 to 105" % name))
    for name in ("start_y", "end_y"):
        if not 0 <= row[name] <= FIELD_WIDTH:
            out.append((n, rule, "%s must be from 0 to 68" % name))
    for id_name, name_name, vocabulary in NAME_COLUMNS:
        if row[id_name] >= len(vocabulary):
            out.append((n, rule, "%s must be from 0 to %d" % (id_name, len(vocabulary) - 1)))
        elif name_name in row and row[name_name] != vocabulary[row[id_name]]:
            out.append((n, rule, "%s must be %s for %s %d" % (name_name, vocabulary[row[id_name]], id_name, row[id_name])))
    return out


def id_findings(n: int, row: Row, previous: Optional[Row], last: Dict[int, int]) -> List[Finding]:
    out: List[Finding] = []
    key = (row["game_id"], row["period_id"], row["action_id"])
    if previous is not None and key < (previous["game_id"], previous["period_id"], previous["action_id"]):
        out.append((n, "ids", "rows must be sorted by game_id, period_id, action_id"))
    expected = last.get(row["game_id"], -1) + 1
    if row["action_id"] != expected:
        out.append((n, "ids", "action_id must be %d here (it runs 0, 1, 2 with no gaps within a game_id)" % expected))
    last[row["game_id"]] = row["action_id"]
    return out


def neighbour(row: Row, other: Optional[Row]) -> Optional[Row]:
    if other is None or other["game_id"] != row["game_id"] or other["period_id"] != row["period_id"]:
        return None
    return other


def dribble_findings(n: int, row: Row, before: Optional[Row], after: Optional[Row]) -> List[Finding]:
    rule = "synthetic-dribble"
    if row["original_event_id"] != "":
        return []
    if row["type_id"] != DRIBBLE:
        return [(n, rule, "a blank original_event_id is only allowed on a dribble row")]
    out: List[Finding] = []
    prev, nxt = neighbour(row, before), neighbour(row, after)
    if prev is None or nxt is None:
        out.append((n, rule, "a synthetic dribble needs a readable row before and after it in the same game_id and period_id"))
    if prev is not None and (row["start_x"], row["start_y"]) != (prev["end_x"], prev["end_y"]):
        out.append((n, rule, "the start must equal the end of the previous row"))
    if nxt is not None:
        if (row["end_x"], row["end_y"]) != (nxt["start_x"], nxt["start_y"]):
            out.append((n, rule, "the end must equal the start of the next row"))
        if row["team_id"] != nxt["team_id"] or row["player_id"] != nxt["player_id"]:
            out.append((n, rule, "team_id and player_id must equal those of the next row"))
    if row["bodypart_id"] != FOOT:
        out.append((n, rule, "the body part must be foot"))
    if row["result_id"] != SUCCESS:
        out.append((n, rule, "the result must be success"))
    return out


def result_findings(n: int, row: Row) -> List[Finding]:
    for result_id, allowed, message in RESULT_TYPES:
        if row["result_id"] == result_id and row["type_id"] not in allowed:
            return [(n, "result-type", message)]
    return []


def evaluate(header: List[Finding], entries: List[Entry]) -> List[Finding]:
    out: List[Finding] = list(header)
    last: Dict[int, int] = {}
    previous: Optional[Row] = None
    for index, (problems, row) in enumerate(entries):
        n = index + 1
        out.extend(problems)
        if row is None:
            previous = None
            continue
        out.extend(range_findings(n, row))
        out.extend(id_findings(n, row, previous, last))
        after = entries[index + 1][1] if index + 1 < len(entries) else None
        before = entries[index - 1][1] if index > 0 else None
        out.extend(dribble_findings(n, row, before, after))
        out.extend(result_findings(n, row))
        previous = row
    return out
