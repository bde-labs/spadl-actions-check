# spadl-actions-check

Catch broken SPADL soccer action tables (bad ids, off-pitch coordinates, gapped action numbering, impossible results) before they reach your models.

[![Checks](https://github.com/bde-labs/spadl-actions-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/spadl-actions-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

**A format check on made-up SPADL soccer action tables.** It follows the socceraction code, not the prose docs, and cannot tell whether events really happened.

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/spadl-actions-check spadl-actions-check path/to/actions.csv

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/spadl-actions-check
spadl-actions-check path/to/actions.csv

# Or clone the repository and run the module on the bundled synthetic samples
git clone https://github.com/bde-labs/spadl-actions-check.git && cd spadl-actions-check
python3 -B -m spadl_actions_check samples/clean.csv
python3 -B -m spadl_actions_check samples/problems.csv
bash check
```

Output of `python3 -B -m spadl_actions_check samples/problems.csv` (exit code 1):

```text
row 1: ranges-and-codes: period_id must be from 1 to 5
row 1: ranges-and-codes: time_seconds must be at least 0
row 2: ranges-and-codes: start_x must be from 0 to 105
row 2: ranges-and-codes: end_y must be from 0 to 68
row 2: ranges-and-codes: type_name must be pass for type_id 0
row 2: ids: rows must be sorted by game_id, period_id, action_id
row 3: ranges-and-codes: bodypart_id must be from 0 to 5
row 3: ranges-and-codes: type_id must be from 0 to 22
row 3: ranges-and-codes: result_id must be from 0 to 5
row 5: ids: action_id must be 4 here (it runs 0, 1, 2 with no gaps within a game_id)
row 6: synthetic-dribble: a blank original_event_id is only allowed on a dribble row
row 7: synthetic-dribble: the end must equal the start of the next row
row 7: synthetic-dribble: team_id and player_id must equal those of the next row
row 7: synthetic-dribble: the body part must be foot
...
problems: 24
note: format rules from the socceraction code at commit 27e7b50, not its prose docs; a valid table can still be wrong football data
```

This is an offline checker for a CSV table of soccer match actions in the SPADL format (a common open format that turns provider event data into one row per on-the-ball action). It checks the columns, the allowed ids and names, the pitch bounds, the row numbering, the rules for "synthetic" dribbles and which results fit which action types. It reads one file, never downloads anything and never imports socceraction. The vocabulary (23 action types, 6 results, 6 body parts, in list order giving the ids) is re-typed from `socceraction/spadl/config.py` at commit `27e7b50b987e2623aa3b8cd4d50dcabdfa64da15` of the ML-KULeuven/socceraction repository (MIT licence), which is what release v1.5.3 ships; the library's prose docs disagree with its code (22 types against 23, other result and body part names) and this tool follows the code. The sample tables are invented: made-up team and player ids, no provider data and no real match. A table can pass here and still be wrong football data; this checks format rules only.

## Use

    python3 -B -m spadl_actions_check ACTIONS_CSV
    bash check

The CSV has a header row with the schema columns `game_id`, `original_event_id` (may be blank), `action_id`, `period_id`, `time_seconds`, `team_id`, `player_id`, `start_x`, `start_y`, `end_x`, `end_y`, `bodypart_id`, `type_id`, `result_id`, and optionally `bodypart_name`, `type_name`, `result_name`. Ids are whole numbers in digits only; times and coordinates are plain decimal numbers (no exponent, NaN or sign plus).

Output is one line per problem, `row N: <rule>: <message>` (rows counted from 1 after the header; header problems are `header: columns: <message>`), then `problems: N` or `no spadl problems`, and a fixed note line. Exit 0 when there is no problem, 1 when there is at least one, 2 for a usage problem or a file that cannot be read, is empty, has no data rows, is not UTF-8 or is over 1,000,000 bytes (one stderr line `error: <file>: <reason>`, nothing on stdout). Messages never repeat text from the file.

## Rules

- `columns`: a missing required column, an unknown extra column or a repeated column is a header problem (with a missing or repeated column the rows are not checked, with only an extra column they are); a value that cannot be read as the column's type, or a row with the wrong number of fields, is a problem for that row, and a row with such a problem gets no other check.
- `ranges-and-codes`: `period_id` 1 to 5; `time_seconds` at least 0; `start_x` and `end_x` from 0 to 105; `start_y` and `end_y` from 0 to 68; `type_id` 0 to 22; `result_id` 0 to 5; `bodypart_id` 0 to 5; a `*_name` column that is present must equal the pinned name for the id.
- `ids`: rows must be sorted by `game_id`, `period_id`, `action_id`; within one `game_id`, `action_id` runs 0, 1, 2 with no gaps (the numbering is counted per game, across periods).
- `synthetic-dribble`: a blank `original_event_id` is allowed only on a `dribble` row. Such a row needs a readable row before and after it in the same `game_id` and `period_id`; its start must equal the previous row's end, its end the next row's start, its `team_id` and `player_id` the next row's, its body part must be `foot` and its result `success`.
- `result-type`: `owngoal` only on `shot`, `shot_penalty` or `shot_freekick`; `yellow_card` and `red_card` only on `foul`; `offside` only on `pass`, `cross`, `freekick_crossed`, `freekick_short`, `corner_crossed` or `corner_short`.

## Open facts and the choices made here

Whether the result and type pairings hold for every provider converter was not checked (the docs give them as examples of special results). Whether a later socceraction commit changes the vocabulary was not checked beyond the release. The same-period neighbour rule for synthetic dribbles is a choice made here. Out of scope: converting provider events to SPADL, direction-of-play detection, Atomic-SPADL, tracking data, any model or valuation code and any download.


## Contributing

Bug reports, new made-up samples and rule fixes are welcome. Open an issue at https://github.com/bde-labs/spadl-actions-check/issues or start a thread at https://github.com/bde-labs/spadl-actions-check/discussions. Run `bash check` before you send a pull request.
