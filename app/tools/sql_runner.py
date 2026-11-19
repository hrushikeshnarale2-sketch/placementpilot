"""Run a student's SQL answer in a throwaway in-memory SQLite database.

Wandbox has no dependable SQL compiler, and SQLite ships with Python, so SQL runs here instead. Every run
gets a fresh `:memory:` database that disappears afterwards, so one student can never see another's
tables. Guard rails: ATTACH (opening files on the server), PRAGMA and extension loading are refused,
the database is capped at about 10 MB, and a run is stopped after 2 seconds.
"""

import sqlite3
import time

MAX_SECONDS = 2.0
MAX_ROWS = 50          # rows shown per result
MAX_CELL = 60          # characters shown per cell
MAX_PAGES = 2560       # x 4 KB pages = 10 MB per run

_DENY = {sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH, sqlite3.SQLITE_PRAGMA}
NO_TABLE_HINT = ("Tip: the database starts empty. Put CREATE TABLE and INSERT statements above your query, "
                 "or in Input, to try it on sample rows.")


def split_statements(sql: str) -> list[str]:
    """Split a script on the semicolons that end statements (not ones inside strings or comments)."""
    statements, buffer = [], ""
    for part in sql.split(";"):
        buffer += part + ";"
        if sqlite3.complete_statement(buffer):
            if buffer.strip(" \t\r\n;"):
                statements.append(buffer.strip())
            buffer = ""
    if buffer.strip(" \t\r\n;"):
        statements.append(buffer.strip().rstrip(";") + ";")   # last statement without a semicolon
    return statements


def _cell(value) -> str:
    text = "NULL" if value is None else str(value)
    return text if len(text) <= MAX_CELL else text[: MAX_CELL - 1] + "…"


def format_table(columns: list[str], rows: list[tuple], more: bool) -> str:
    """A plain-text table, like the sqlite3 shell's column mode."""
    cells = [[_cell(v) for v in row] for row in rows]
    widths = [max([len(c)] + [len(r[i]) for r in cells]) for i, c in enumerate(columns)]

    def line(values: list[str]) -> str:
        return "  ".join(v.ljust(w) for v, w in zip(values, widths, strict=True)).rstrip()

    out = [line(columns), line(["-" * w for w in widths])] + [line(r) for r in cells]
    count = f"{len(rows)}{'+' if more else ''} row{'s' if len(rows) != 1 or more else ''}"
    return "\n".join(out + [f"({count}{', first ' + str(MAX_ROWS) + ' shown' if more else ''})"])


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", isolation_level=None)
    conn.execute(f"PRAGMA max_page_count = {MAX_PAGES}")
    conn.set_authorizer(lambda action, *_: sqlite3.SQLITE_DENY if action in _DENY else sqlite3.SQLITE_OK)
    deadline = time.monotonic() + MAX_SECONDS
    conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)
    return conn


def run_sql(code: str, setup: str = "") -> dict:
    """Run `setup` then `code`; show every SELECT result. Same shape as code_runner.run_code."""
    conn, outputs = _connect(), []
    try:
        for statement in split_statements(setup) + split_statements(code):
            cursor = conn.execute(statement)
            if cursor.description:
                rows = cursor.fetchmany(MAX_ROWS + 1)
                outputs.append(format_table([d[0] for d in cursor.description], rows[:MAX_ROWS], len(rows) > MAX_ROWS))
        return _result(True, "\n\n".join(outputs), "")
    except sqlite3.OperationalError as exc:
        message = "Stopped: the query ran longer than 2 seconds." if "interrupted" in str(exc) else f"Error: {exc}"
        if "no such table" in str(exc):
            message += "\n" + NO_TABLE_HINT
        return _result(False, "\n\n".join(outputs), message)
    except (sqlite3.Error, sqlite3.Warning) as exc:
        return _result(False, "\n\n".join(outputs), f"Error: {exc}")
    finally:
        conn.close()


def _result(ok: bool, output: str, error: str) -> dict:
    return {"ok": ok, "status": "0" if ok else "1", "signal": "", "compiler": f"sqlite-{sqlite3.sqlite_version}",
            "output": output, "error": error}
