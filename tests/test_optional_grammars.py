"""Verify optional CSS and HTML Tree-sitter grammar handling."""

import importlib.abc
import os
from pathlib import Path
import subprocess
import sys

import pytest

from tskel import cli, parse_source
from tskel.language_handlers import CssHandler, HtmlHandler


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = PROJECT_ROOT / "src"


def _python_env() -> dict[str, str]:
    env = os.environ.copy()
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = str(SRC_ROOT) + (os.pathsep + existing if existing else "")
    return env


def test_help_succeeds_when_css_and_html_grammars_are_missing() -> None:
    program = """
import sys
sys.modules['tree_sitter_css'] = None
sys.modules['tree_sitter_html'] = None
from tskel import cli
raise SystemExit(cli.main(['--help']))
"""
    result = subprocess.run(
        [sys.executable, "-c", program],
        capture_output=True, text=True, env=_python_env(), check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "usage:" in result.stdout.lower()


def test_python_css_html_skips_missing_grammars_with_two_warnings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / "sample.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (tmp_path / "style.css").write_text(".box { color: red; }\n", encoding="utf-8")
    (tmp_path / "page.html").write_text("<div>hello</div>\n", encoding="utf-8")
    (tmp_path / "other.htm").write_text("<p>world</p>\n", encoding="utf-8")

    monkeypatch.setitem(sys.modules, "tree_sitter_css", None)
    monkeypatch.setitem(sys.modules, "tree_sitter_html", None)

    cli.main([str(tmp_path), "--quiet"])
    captured = capsys.readouterr()

    assert "def add(a, b):" in captured.out
    assert "style.css" not in captured.out
    assert "page.html" not in captured.out
    warnings = [line for line in captured.err.splitlines() if line.startswith("Warning: skipping ")]
    assert len(warnings) == 2
    assert any("pip install tree-sitter-css" in line for line in warnings)
    assert any("pip install tree-sitter-html" in line for line in warnings)


def test_lang_css_with_missing_grammar_warns_once_and_outputs_empty_outline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / "a.css").write_text(".a { color: red; }\n", encoding="utf-8")
    (tmp_path / "b.css").write_text(".b { color: blue; }\n", encoding="utf-8")
    monkeypatch.setitem(sys.modules, "tree_sitter_css", None)

    cli.main([str(tmp_path), "--lang=css", "--quiet"])
    captured = capsys.readouterr()

    assert captured.out.strip() == ""
    assert captured.err.strip() == (
        "Warning: skipping .css files. Install the grammar with: pip install tree-sitter-css"
    )


def test_json_output_pipes_to_tskel_report_while_warnings_stay_on_stderr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / "sample.py").write_text("def greet():\n    return 'hi'\n", encoding="utf-8")
    (tmp_path / "style.css").write_text(".box { color: red; }\n", encoding="utf-8")
    monkeypatch.setitem(sys.modules, "tree_sitter_css", None)

    cli.main([str(tmp_path), "--json", "--quiet"])
    captured = capsys.readouterr()

    assert "Warning: skipping .css files." in captured.err
    report = subprocess.run(
        [sys.executable, "-m", "tskel_report"],
        input=captured.out.encode("utf-8"),
        cwd=tmp_path, capture_output=True, env=_python_env(), check=False,
    )
    assert report.returncode == 0, report.stderr
    assert (tmp_path / "report.html").is_file()


def test_installed_css_and_html_grammars_preserve_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / "style.css").write_text("/* heading */\n.box { color: red; }\n", encoding="utf-8")
    (tmp_path / "page.html").write_text("<!-- banner -->\n<div>hello</div>\n", encoding="utf-8")

    cli.main([str(tmp_path), "--comment", "--quiet"])
    captured = capsys.readouterr()

    assert captured.err == ""
    assert "style.css" in captured.out
    assert "page.html" in captured.out


@pytest.mark.parametrize(("handler_cls", "module_name", "expected_package"), [
    (CssHandler, "tree_sitter_css", "tree-sitter-css"),
    (HtmlHandler, "tree_sitter_html", "tree-sitter-html"),
])
def test_get_parser_and_parse_source_raise_runtime_error_when_grammar_missing(
    monkeypatch: pytest.MonkeyPatch, handler_cls: type, module_name: str, expected_package: str,
) -> None:
    monkeypatch.setitem(sys.modules, module_name, None)
    handler = handler_cls()

    with pytest.raises(RuntimeError, match=f"pip install {expected_package}"):
        handler.get_parser()
    with pytest.raises(RuntimeError, match=f"pip install {expected_package}"):
        parse_source(b"body {}", handler)


@pytest.mark.parametrize(("handler_cls", "module_name"), [
    (CssHandler, "tree_sitter_css"),
    (HtmlHandler, "tree_sitter_html"),
])
def test_nested_import_error_inside_grammar_package_is_reraised(
    monkeypatch: pytest.MonkeyPatch, handler_cls: type, module_name: str,
) -> None:
    class FailingFinder(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path, target=None):
            if fullname == module_name:
                raise ModuleNotFoundError("No module named '_internal_dep'", name="_internal_dep")
            return None

    monkeypatch.delitem(sys.modules, module_name, raising=False)
    monkeypatch.setattr(sys, "meta_path", [FailingFinder(), *sys.meta_path])

    with pytest.raises(ModuleNotFoundError) as exc_info:
        handler_cls()
    assert exc_info.value.name == "_internal_dep"
