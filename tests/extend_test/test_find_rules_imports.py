"""Protect find-rule imports and serialized class references for Python callers."""

import importlib
import pickle
import subprocess
import sys

import pytest

from tskel.extraction import find_rules


# Request: Rename the feature module -> retain supported imports and type identity.
@pytest.mark.parametrize('path', [
    'tskel.find_rules', 'tskel.extraction.find_rules',
    'tskel.find_extractor', 'tskel.extraction.find_extractor',
])
def test_find_rules_imports_identify_one_module(path: str):
    module = importlib.import_module(path)
    package_path, attribute = path.rsplit('.', 1)

    assert module is find_rules
    assert getattr(importlib.import_module(package_path), attribute) is find_rules
    for name in ('FindRule', 'FindTarget', 'FindRuleMatch', 'FindRuleResult',
                 'FindRuleExtractor', 'CommentTagExtractor'):
        exported_type = getattr(find_rules, name)
        reference = f'c{path}\n{name}\n.'.encode('ascii')
        assert exported_type.__module__ == 'tskel.extraction.find_rules'
        assert pickle.loads(reference) is exported_type


# Request: Preserve public access -> importing a supported path first works in a new process.
@pytest.mark.parametrize('path', ['tskel.find_rules', 'tskel.extraction.find_extractor'])
def test_find_rules_import_works_in_fresh_process(path: str):
    result = subprocess.run(
        [sys.executable, '-c', f'from {path} import FindRule; assert FindRule.__module__ == "tskel.extraction.find_rules"'],
        capture_output=True, text=True, check=False,
    )

    assert result.returncode == 0, result.stderr
