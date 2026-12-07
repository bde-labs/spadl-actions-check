import contextlib
import io
import os
import unittest
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from spadl_actions_check.checks import NOTE, evaluate
from spadl_actions_check.cli import main
from spadl_actions_check.model import InputError, OPTIONAL, REQUIRED, load
from spadl_actions_check.rules import ACTIONTYPES, BODYPARTS, RESULTS, parse_decimal, parse_uint

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLUMNS = list(REQUIRED) + list(OPTIONAL)
VOCABULARIES = (("bodypart_id", "bodypart_name", BODYPARTS), ("type_id", "type_name", ACTIONTYPES), ("result_id", "result_name", RESULTS))
Table = List[Dict[str, str]]


def make(action: int, **changes: str) -> Dict[str, str]:
    """A consistent row: names follow the ids unless a name is given in the changes."""
    row = {"game_id": "1", "original_event_id": "e%d" % action, "action_id": str(action), "period_id": "1", "time_seconds": "10.5",
           "team_id": "10", "player_id": "101", "start_x": "50", "start_y": "30", "end_x": "55", "end_y": "31",
           "bodypart_id": "0", "type_id": "0", "result_id": "1"}
    row.update(changes)
    for id_name, name_name, vocabulary in VOCABULARIES:
        if name_name not in changes:
            index = int(row[id_name])
            row[name_name] = vocabulary[index] if index < len(vocabulary) else "x"
    return row


def csv_bytes(rows: Table, columns: Optional[List[str]] = None) -> bytes:
    cols = columns if columns is not None else COLUMNS
    lines = [",".join(cols)] + [",".join(r.get(c, "") for c in cols) for r in rows]
    return (chr(10).join(lines) + chr(10)).encode("utf-8")


def problems(rows: Table, columns: Optional[List[str]] = None) -> List[Tuple[int, str]]:
    header, entries = load(csv_bytes(rows, columns))
    return [(n, rule) for n, rule, _ in evaluate(header, entries)]


def messages(rows: Table, columns: Optional[List[str]] = None) -> List[str]:
    header, entries = load(csv_bytes(rows, columns))
    return [text for _, _, text in evaluate(header, entries)]


def one(**changes: str) -> List[Tuple[int, str]]:
    return problems([make(0, **changes)])


def run(args: List[str]) -> List[object]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return [code, out.getvalue(), err.getvalue()]


def sample(name: str) -> str:
    return os.path.join(ROOT, "samples", name)


def input_error(data: bytes) -> str:
    try:
        load(data)
    except InputError as exc:
        return str(exc)
    return ""


class SpadlTests(unittest.TestCase):
    def test_clean_table_exits_zero(self) -> None:
        self.assertEqual(problems([make(0)]), [])
        self.assertEqual(problems([make(0)], list(REQUIRED)), [])
        code, out, err = run([sample("clean.csv")])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, "no spadl problems" + chr(10) + NOTE + chr(10))
        self.assertIn("wrong football data", NOTE)

    def test_columns_and_unreadable_values(self) -> None:
        for name in REQUIRED:
            with self.subTest(name=name):
                cols = [c for c in COLUMNS if c != name]
                self.assertEqual(messages([make(0)], cols), ["the required column %s is missing" % name])
        self.assertEqual(messages([make(0, extra="1")], COLUMNS + ["extra"]), ["header column 18 is not a column of the SPADL schema"])
        self.assertEqual(problems([make(0)], list(REQUIRED) + ["foo"]), [(0, "columns")])
        self.assertEqual(messages([make(0)], COLUMNS + ["type_id"]), ["header column 18 repeats an earlier column"])
        for name in ("game_id", "action_id", "period_id", "team_id", "player_id", "bodypart_id", "type_id", "result_id"):
            for bad in ("", "-1", "1.5", "x", " 1", "1" * 19):
                with self.subTest(name=name, bad=bad):
                    self.assertEqual(one(**{name: bad, name.replace("_id", "_name"): "x"}), [(1, "columns")])
        for name in ("time_seconds", "start_x", "start_y", "end_x", "end_y"):
            for bad in ("", "x", "1e3", "nan", "inf", ".5", "5.", "+5", "1,5", "1" * 31):
                with self.subTest(name=name, bad=bad):
                    self.assertEqual(one(**{name: bad}), [(1, "columns")])
        self.assertEqual(messages([make(0, start_x="abc")]), ["start_x cannot be read as a plain decimal number"])
        self.assertEqual(messages([make(0, team_id="x")]), ["team_id cannot be read as a whole number"])
        header, entries = load((",".join(COLUMNS) + chr(10) + "1,2,3" + chr(10)).encode("utf-8"))
        self.assertEqual([(n, r) for n, r, _ in evaluate(header, entries)], [(1, "columns")])
        self.assertEqual((parse_uint("007"), parse_uint("-1")), (7, None))
        self.assertEqual((parse_decimal("-0.5"), parse_decimal("12"), parse_decimal("1.2.3")), (Decimal("-0.5"), Decimal("12"), None))

    def test_ranges_and_codes(self) -> None:
        for period in ("1", "5"):
            self.assertEqual(one(period_id=period), [])
        for period in ("0", "6"):
            self.assertEqual(one(period_id=period), [(1, "ranges-and-codes")])
        self.assertEqual(one(time_seconds="0"), [])
        self.assertEqual(one(time_seconds="-0.01"), [(1, "ranges-and-codes")])
        for name, high in (("start_x", "105"), ("end_x", "105"), ("start_y", "68"), ("end_y", "68")):
            with self.subTest(name=name):
                self.assertEqual(one(**{name: "0"}), [])
                self.assertEqual(one(**{name: high}), [])
                self.assertEqual(one(**{name: high + ".01"}), [(1, "ranges-and-codes")])
                self.assertEqual(one(**{name: "-0.5"}), [(1, "ranges-and-codes")])
        self.assertEqual(messages([make(0, end_y="68.5")]), ["end_y must be from 0 to 68"])
        for name, size in (("type_id", 23), ("result_id", 6), ("bodypart_id", 6)):
            with self.subTest(name=name):
                self.assertEqual(one(**{name: str(size - 1)}) in ([], [(1, "result-type")], [(1, "synthetic-dribble")]), True)
                self.assertEqual(one(**{name: str(size)}), [(1, "ranges-and-codes")])
        self.assertEqual(messages([make(0, type_id="23")]), ["type_id must be from 0 to 22"])
        self.assertEqual(messages([make(0, result_id="6")]), ["result_id must be from 0 to 5"])

    def test_vocabulary_and_names(self) -> None:
        self.assertEqual((len(ACTIONTYPES), len(RESULTS), len(BODYPARTS)), (23, 6, 6))
        self.assertEqual((ACTIONTYPES[0], ACTIONTYPES[8], ACTIONTYPES[11], ACTIONTYPES[21], ACTIONTYPES[22]), ("pass", "foul", "shot", "dribble", "goalkick"))
        self.assertEqual((RESULTS[1], RESULTS[3], BODYPARTS[3], BODYPARTS[5]), ("success", "owngoal", "head/other", "foot_right"))
        for type_id in range(23):
            if type_id not in (8, 21):
                with self.subTest(type_id=type_id):
                    self.assertEqual(problems([make(0, type_id=str(type_id))]), [])
        for body_id in range(6):
            self.assertEqual(problems([make(0, bodypart_id=str(body_id))]), [])
        for result_id in (0, 1):
            self.assertEqual(problems([make(0, result_id=str(result_id))]), [])
        self.assertEqual(messages([make(0, type_name="shot")]), ["type_name must be pass for type_id 0"])
        self.assertEqual(messages([make(0, result_name="fail")]), ["result_name must be success for result_id 1"])
        self.assertEqual(messages([make(0, bodypart_name="head")]), ["bodypart_name must be foot for bodypart_id 0"])
        self.assertEqual(one(type_name=""), [(1, "ranges-and-codes")])
        self.assertEqual(problems([make(0, type_name="x")], list(REQUIRED)), [])

    def test_row_numbering_and_sorting(self) -> None:
        ok = [make(0), make(1), make(2, period_id="2"), make(3, period_id="2")]
        self.assertEqual(problems(ok), [])
        self.assertEqual(problems([make(0), make(1), make(0, game_id="2"), make(1, game_id="2")]), [])
        self.assertEqual(problems([make(1)]), [(1, "ids")])
        self.assertEqual(messages([make(1)]), ["action_id must be 0 here (it runs 0, 1, 2 with no gaps within a game_id)"])
        self.assertEqual(problems([make(0), make(2)]), [(2, "ids")])
        self.assertEqual(messages([make(0), make(0)]), ["action_id must be 1 here (it runs 0, 1, 2 with no gaps within a game_id)"])
        self.assertEqual(problems([make(1), make(0)]), [(1, "ids"), (2, "ids"), (2, "ids")])
        self.assertEqual(problems([make(0, period_id="2"), make(1, period_id="1")]), [(2, "ids")])
        self.assertEqual(problems([make(0, game_id="2"), make(0, game_id="1")]), [(2, "ids")])
        self.assertEqual(problems([make(0), make(1, start_x="x"), make(2)]), [(2, "columns"), (3, "ids")])

    def test_synthetic_dribble_rules(self) -> None:
        before = make(0, end_x="60", end_y="30")
        after = make(2, start_x="62", start_y="28", player_id="102")
        def dribble(**changes: str) -> Dict[str, str]:
            fields = dict(original_event_id="", type_id="21", start_x="60", start_y="30", end_x="62", end_y="28", player_id="102")
            fields.update(changes)
            return make(1, **fields)

        good = dribble()
        self.assertEqual(problems([before, good, after]), [])
        self.assertEqual(problems([before, dribble(original_event_id="x1"), after]), [])
        self.assertEqual(problems([before, dribble(start_x="60.00", end_y="28.0"), after]), [])
        self.assertEqual(problems([make(0, original_event_id=""), make(1)]), [(1, "synthetic-dribble")])
        self.assertEqual(messages([make(0, original_event_id="")]), ["a blank original_event_id is only allowed on a dribble row"])
        for change in (dict(start_x="61"), dict(start_y="31"), dict(end_x="63"), dict(end_y="29"), dict(player_id="103"), dict(team_id="11"), dict(bodypart_id="1"), dict(result_id="0")):
            with self.subTest(change=change):
                self.assertEqual(problems([before, dribble(**change), after]), [(2, "synthetic-dribble")])
        first = dict(dribble(), action_id="0")
        self.assertEqual(problems([first, make(1, start_x="62", start_y="28", player_id="102")]), [(1, "synthetic-dribble")])
        self.assertEqual(problems([before, dribble()]), [(2, "synthetic-dribble")])
        self.assertEqual(problems([before, good, make(2, start_x="62", start_y="28", player_id="102", period_id="2")]), [(2, "synthetic-dribble")])
        self.assertEqual(problems([before, good, make(2, start_x="62", start_y="28", player_id="102", game_id="2")]), [(2, "synthetic-dribble"), (3, "ids")])

    def test_result_type_pairings(self) -> None:
        def verdict(type_id: int, result_id: int) -> List[Tuple[int, str]]:
            return problems([make(0, type_id=str(type_id), result_id=str(result_id), original_event_id="e")])

        for type_id in (11, 12, 13):
            self.assertEqual(verdict(type_id, 3), [])
        for type_id in (0, 1, 8, 14, 22):
            self.assertEqual(verdict(type_id, 3), [(1, "result-type")])
        for result_id in (4, 5):
            self.assertEqual(verdict(8, result_id), [])
            for type_id in (0, 11, 22):
                self.assertEqual(verdict(type_id, result_id), [(1, "result-type")])
        for type_id in (0, 1, 3, 4, 5, 6):
            self.assertEqual(verdict(type_id, 2), [])
        for type_id in (2, 7, 8, 11, 14, 22):
            self.assertEqual(verdict(type_id, 2), [(1, "result-type")])
        for result_id in (0, 1):
            for type_id in range(23):
                if type_id != 21:
                    self.assertEqual(verdict(type_id, result_id), [])
        self.assertEqual(messages([make(0, type_id="0", result_id="4")]), ["yellow_card is only allowed on a foul"])
        self.assertEqual(messages([make(0, type_id="0", result_id="5")]), ["red_card is only allowed on a foul"])
        self.assertEqual(messages([make(0, type_id="0", result_id="3")]), ["owngoal is only allowed on a shot, shot_penalty or shot_freekick"])
        self.assertEqual(len(messages([make(0, type_id="2", result_id="2")])), 1)

    def test_input_errors_exit_two(self) -> None:
        cases = [
            (b"", "the file is empty"),
            ((",".join(COLUMNS) + chr(10)).encode("utf-8"), "the file has no data rows"),
            (bytes([255, 254, 65]), "the file is not UTF-8"),
            (b"x" * 1000001, "the file is larger than 1,000,000 bytes"),
        ]
        for data, message in cases:
            with self.subTest(message=message):
                self.assertEqual(input_error(data), message)
        self.assertEqual(input_error(csv_bytes([make(0)])), "")
        code, out, err = run([sample("missing.csv")])
        self.assertEqual((code, out, err), (2, "", "error: " + sample("missing.csv") + ": cannot read file" + chr(10)))
        for args in ([], ["a", "b"], [""], ["--bogus"]):
            with self.subTest(args=args):
                self.assertEqual(run(args), [2, "", "error: expected ACTIONS_CSV" + chr(10)])

    def test_problem_samples_and_output(self) -> None:
        code, out, err = run([sample("problems.csv")])
        self.assertEqual((code, err), (1, ""))
        lines = out.split(chr(10))
        self.assertEqual(lines[0], "row 1: ranges-and-codes: period_id must be from 1 to 5")
        self.assertIn("row 7: synthetic-dribble: the body part must be foot", lines)
        self.assertIn("row 13: columns: the row has 3 fields, expected 17", lines)
        self.assertEqual(lines[-3], "problems: 24")
        self.assertEqual(lines[-2], NOTE)
        self.assertTrue(all(32 <= ord(ch) < 127 for ch in out.replace(chr(10), "")))
        code, out, err = run([sample("bad_columns.csv")])
        self.assertEqual((code, err), (1, ""))
        self.assertEqual(out.split(chr(10))[:3], ["header: columns: header column 16 is not a column of the SPADL schema", "header: columns: the required column result_id is missing", "problems: 2"])
