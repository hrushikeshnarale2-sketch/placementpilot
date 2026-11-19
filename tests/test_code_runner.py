"""Run Code (Wandbox): compiler choice, success, compile errors, failures and limits."""

import httpx
import respx

from app.tools.code_runner import pick_compiler, run_code

LIST = "https://wandbox.org/api/list.json"
COMPILE = "https://wandbox.org/api/compile.json"
COMPILERS = [
    {"name": "gcc-head", "language": "C++", "displayable": True},
    {"name": "gcc-13.2.0", "language": "C++", "displayable": True},
    {"name": "cpython-3.12.7", "language": "Python", "displayable": True},
    {"name": "gcc-13.2.0-c", "language": "C", "displayable": True},
]


def test_pick_compiler_prefers_stable_builds():
    assert pick_compiler(COMPILERS, "cpp") == "gcc-13.2.0"
    assert pick_compiler(COMPILERS, "python") == "cpython-3.12.7"
    assert pick_compiler(COMPILERS, "java") is None


@respx.mock
def test_successful_run_sends_code_and_stdin():
    respx.get(LIST).mock(return_value=httpx.Response(200, json=COMPILERS))
    route = respx.post(COMPILE).mock(return_value=httpx.Response(200, json={
        "status": "0", "program_output": "5\n", "compiler_error": "", "program_error": ""}))
    r = run_code("python", "print(int(input()) + 2)", "3")
    assert r["ok"] and r["output"] == "5\n" and r["compiler"] == "cpython-3.12.7"
    sent = route.calls[0].request.read().decode()
    assert '"stdin":"3"' in sent.replace(" ", "") and "cpython-3.12.7" in sent


@respx.mock
def test_compile_error_is_data_not_an_exception():
    respx.get(LIST).mock(return_value=httpx.Response(200, json=COMPILERS))
    respx.post(COMPILE).mock(return_value=httpx.Response(200, json={
        "status": "1", "compiler_error": "prog.cc:1: error: expected ';'", "program_output": ""}))
    r = run_code("cpp", "int main(){return 0}")
    assert not r["ok"] and "expected ';'" in r["error"]


@respx.mock
def test_wandbox_down_gives_error_and_hint():
    respx.get(LIST).mock(return_value=httpx.Response(200, json=COMPILERS))
    route = respx.post(COMPILE).mock(return_value=httpx.Response(503))
    r = run_code("cpp", "int main(){}")
    assert "error" in r and "hint" in r
    assert route.call_count == 1  # a run is never retried


def test_input_checks(monkeypatch):
    assert "hint" in run_code("cobol", "x")
    assert "hint" in run_code("python", "   ")
    assert "hint" in run_code("python", "x" * 20_001)
    monkeypatch.setenv("CODE_RUNNER_ENABLED", "false")
    from app.core.config import get_settings

    get_settings.cache_clear()
    assert "switched off" in run_code("python", "print(1)")["error"]


# ---------- SQL (local SQLite, no Wandbox) ----------

SCHEMA = """CREATE TABLE customers (customer_id INTEGER, name TEXT);
CREATE TABLE orders (order_id INTEGER, customer_id INTEGER, total_amount REAL);
INSERT INTO customers VALUES (1, 'Asha'), (2, 'Ravi');
INSERT INTO orders VALUES (10, 1, 250.5), (11, 1, 99), (12, 3, 10);"""


def test_sql_join_runs_locally_with_setup_from_stdin():
    query = ("SELECT c.name, o.total_amount FROM customers c "
             "INNER JOIN orders o ON c.customer_id = o.customer_id ORDER BY o.order_id;")
    r = run_code("sql", query, SCHEMA)
    assert r["ok"] and r["compiler"].startswith("sqlite-")
    assert "Asha  250.5" in r["output"] and "(2 rows)" in r["output"]


def test_sql_schema_can_live_in_the_answer_and_semicolons_in_strings_survive():
    r = run_code("sql", SCHEMA + "\nSELECT 'a;b' AS x")
    assert r["ok"] and "a;b" in r["output"]


def test_sql_missing_table_explains_the_empty_database():
    r = run_code("sql", "SELECT * FROM customers;")
    assert not r["ok"] and "no such table" in r["error"] and "CREATE TABLE" in r["error"]


def test_sql_cannot_touch_files_or_pragmas():
    for bad in ("ATTACH DATABASE 'data/placementpilot.db' AS x;", "PRAGMA max_page_count = 999999;"):
        r = run_code("sql", bad)
        assert not r["ok"] and "not authorized" in r["error"]


def test_sql_endless_query_is_stopped():
    r = run_code("sql", "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT count(*) FROM n;")
    assert not r["ok"] and "2 seconds" in r["error"]


def test_sql_long_results_are_cut():
    r = run_code("sql", "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n LIMIT 80) SELECT i FROM n;")
    assert r["ok"] and "first 50 shown" in r["output"]
