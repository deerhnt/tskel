"""Exercise the report through its installed module interface."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest


@pytest.fixture(autouse=True)
def _use_checkout(monkeypatch: pytest.MonkeyPatch) -> None:
    existing = os.environ.get("PYTHONPATH")
    source = str(Path(__file__).resolve().parents[1] / "src")
    monkeypatch.setenv("PYTHONPATH", source + (os.pathsep + existing if existing else ""))


def _report(
    *args: str, data: bytes | None = None, cwd: Path | None = None,
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "-m", "tskel_report", *args],
        input=data, cwd=cwd, capture_output=True, check=False,
    )


def _payload(document: bytes) -> dict:
    match = re.search(rb'<script type="application/json" id="data">(.*?)</script>', document, re.S)
    assert match is not None
    return json.loads(match[1])


@pytest.mark.parametrize("use_stdin", [True, False])
def test_report_defaults_to_report_html(tmp_path: Path, use_stdin: bool) -> None:
    data = b'{"schema_version":2,"files":[{"path":"repo.py"}]}'
    if use_stdin:
        result = _report(data=data, cwd=tmp_path)
    else:
        (tmp_path / "input.json").write_bytes(data)
        result = _report("input.json", cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert result.stdout == b""
    assert _payload((tmp_path / "report.html").read_bytes())["files"][0]["path"] == "repo.py"


def test_declaration_filters_include_constructors_and_global_functions() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required to exercise the report's JavaScript")
    report = _report("-o", "-", data=json.dumps({
        "schema_version": 2,
        "files": [{"path": "sample.php", "declarations": [
            {"kind": "class", "name": "Repo", "members": [
                {"kind": "constructor", "name": "__construct", "qualified_name": "Repo.__construct",
                 "visibility": "private"},
                {"kind": "method", "name": "build", "qualified_name": "Repo.build", "visibility": "public",
                 "modifiers": ["static"]},
            ]},
            {"kind": "function", "name": "helper", "visibility": "protected"},
            {"kind": "function", "name": "staticHelper", "modifiers": ["static"]},
        ]}],
    }).encode("utf-8"))
    assert report.returncode == 0, report.stderr
    app = re.search(rb"<script>\s*(function app[\s\S]*?)</script>", report.stdout)
    assert app is not None
    script = (
        "const document = {getElementById: () => ({textContent: "
        + json.dumps(json.dumps(_payload(report.stdout))) + "})};\n"
        + app[1].decode("utf-8")
        + """
const assert = require("node:assert/strict");
const ui = app();
const names = () => ui.filtered.map(row => row.name);
ui.staticModes = ["static"];
assert.deepEqual(names(), ["Repo", "Repo.build", "staticHelper"]);
ui.staticModes = ["non-static"];
assert.deepEqual(names(), ["Repo", "Repo.__construct", "helper"]);
ui.vis = ["private"];
assert.deepEqual(names(), ["Repo", "Repo.__construct"]);
ui.vis = ["protected"];
assert.deepEqual(names(), ["Repo", "helper"]);
ui.staticModes = ["static"];
ui.vis = ["public"];
assert.deepEqual(names(), ["Repo", "Repo.build"]);
ui.vis = [""];
assert.deepEqual(names(), ["Repo", "staticHelper"]);
"""
    )
    result = subprocess.run([node, "-"], input=script.encode("utf-8"), capture_output=True)
    assert result.returncode == 0, result.stderr.decode("utf-8", errors="replace")


@pytest.mark.parametrize(("level", "tier"), [(1, "1-2"), (3, "3-4"), (5, "5")])
def test_report_accepts_real_tskel_output(level: int, tier: str) -> None:
    generated = subprocess.check_output(
        [sys.executable, "-m", "tskel.cli", "examples/styles/repo.py",
         "--json", f"--json_level={level}", "--quiet"],
    )
    result = _report("-o", "-", data=generated)
    assert result.returncode == 0, result.stderr
    assert result.stderr == b""
    payload = _payload(result.stdout)
    assert payload["level"] == tier
    assert payload["items"]["decl"][0]["name"] == "Repo"
    assert any(row["name"] == "Repo.label" for row in payload["items"]["decl"]) == (level >= 3)
    if level == 5:
        rows = {row["name"]: row for row in payload["items"]["decl"]}
        for name, prefix in [("Repo", "class Repo"), ("Repo.label", "def label"), ("Repo.LIMIT", "LIMIT:")]:
            row = rows[name]
            lines = Path("examples/styles/repo.py").read_text(encoding="utf-8").splitlines()
            assert lines[row["line"] - 1].lstrip().startswith(prefix)


def test_report_writes_html_with_safe_title_and_source(tmp_path: Path) -> None:
    source = tmp_path / "input.json"
    source.write_text(json.dumps({
        "schema_version": 2, "meta": {"title": "Project <A>"},
        "files": [{"path": "test.py", "declarations": [
            {"kind": "function", "name": "run", "source": "</script> __TITLE__"},
        ]}],
    }), encoding="utf-16")
    output = tmp_path / "report.html"

    result = _report(str(source), f"--output={output}")
    assert result.returncode == 0, result.stderr
    assert result.stdout == b""
    document = output.read_bytes()
    assert b"<title>tskel report: Project &lt;A&gt;</title>" in document
    assert _payload(document)["items"]["decl"][0]["source"] == "</script> __TITLE__"
    override = _report(str(source), "--output=-", "--title=Custom __DATA__")
    assert b"<title>Custom __DATA__</title>" in override.stdout


def test_report_warns_about_partial_input_and_rejects_wrong_format() -> None:
    data = b'prompt\n{"schema_version": 1, "files": [{"path": "sample.py"}, null]}\n(.venv)'
    result = _report("-o", "-", data=data)
    assert result.returncode == 0
    assert b"warning:" in result.stderr
    assert len(_payload(result.stdout)["notes"]) == 2

    invalid = _report(data=b'{"findings":[]}')
    assert invalid.returncode == 1
    assert invalid.stdout == b""
    assert b'files' in invalid.stderr


@pytest.mark.parametrize("option", ["--quiet", "-q"])
def test_report_rejects_removed_quiet_option(option: str) -> None:
    result = _report(option, data=b'{"schema_version":2,"files":[]}')
    assert result.returncode == 2
    assert b"unrecognized arguments" in result.stderr


@pytest.mark.parametrize(("config", "paths", "tab", "kind"), [
    ("examples/find_rules/settings.yaml", ("examples/find_rules/sample.py",), "find", "audit_markers"),
    ("examples/relations/settings.yaml", (), "relation", "call_static"),
])
def test_report_retains_tskel_evidence(config: str, paths: tuple[str, ...], tab: str, kind: str) -> None:
    generated = subprocess.check_output(
        [sys.executable, "-m", "tskel.cli", *paths, "--json", f"--config={config}", "--quiet"],
    )
    result = _report("-o", "-", data=generated)
    assert result.returncode == 0, result.stderr
    assert any(row["kind"] == kind for row in _payload(result.stdout)["items"][tab])


def test_report_retains_repeated_class_declarations() -> None:
    data = json.dumps({
        "schema_version": 2,
        "files": [{"path": "repo.py", "declarations": [
            {"kind": "class", "name": "Repo", "span": {"start_byte": 0, "end_byte": 10}},
            {"kind": "class", "name": "Repo", "span": {"start_byte": 11, "end_byte": 21}},
        ]}],
    }).encode("utf-8")
    result = _report("-o", "-", data=data)
    assert result.returncode == 0, result.stderr
    assert [row["start"] for row in _payload(result.stdout)["items"]["decl"]] == [0, 11]
