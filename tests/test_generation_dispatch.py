"""Preserve language dispatch through public generation and processor injection."""

from pathlib import Path

import pytest

from tskel import ContextGenerator, JavaScriptHandler, LanguageHandler, PythonHandler
from tskel.extraction.comment_extractor import CommentType
from tskel.file_processor import FileProcessor


@pytest.mark.parametrize('selector', ['py', '.PY3', ' py ', 'unknown'])
def test_explicit_selection_reuses_processor_across_registered_suffixes(tmp_path: Path, selector: str):
    handler = PythonHandler()
    paths = []
    for filename, name in [('first.py', 'First'), ('alias.py3', 'Alias'),
                           ('forced.js', 'Forced'), ('unsupported.txt', 'Unsupported')]:
        path = tmp_path / filename
        path.write_text(f'class {name}: pass\n', encoding='utf-8')
        paths.append(str(path))
    calls: list[LanguageHandler] = []

    def processor_factory(selected: LanguageHandler, comment_types: set[CommentType]) -> FileProcessor:
        """Record each selected processor while retaining normal extraction."""
        calls.append(selected)
        return FileProcessor(selected, comment_types=comment_types)

    generator = ContextGenerator(
        [handler, JavaScriptHandler()], selected_lang=selector,
        file_processor_factory=processor_factory,
    )
    for _ in range(2):
        result = generator.generate_with_report(paths)
        assert result.class_names == ([] if selector == 'unknown' else ['First', 'Alias', 'Forced'])
        assert result.processed_file_count == (0 if selector == 'unknown' else 3)
    assert calls == ([] if selector == 'unknown' else [handler, handler])


def test_selected_language_keeps_directory_discovery_suffixes(tmp_path: Path):
    for filename in ('first.py', 'alias.py3', 'other.js'):
        (tmp_path / filename).write_text('class Repo: pass\n', encoding='utf-8')

    result = ContextGenerator(
        [PythonHandler(), JavaScriptHandler()], selected_lang='py',
    ).generate_with_report([str(tmp_path)])

    assert result.processed_file_count == 2
    assert 'first.py' in result.document and 'alias.py3' in result.document
    assert 'other.js' not in result.document


def test_unknown_selection_still_rejects_duplicate_registrations():
    with pytest.raises(ValueError, match='Duplicate file extension registered'):
        ContextGenerator([PythonHandler(), PythonHandler()], selected_lang='unknown')
