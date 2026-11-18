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
