"""Verify allocation reductions preserve metadata and mutable input ownership."""

from dataclasses import replace
from unittest.mock import patch
from weakref import ref

import pytest

from tskel.ast_walker import AstWalker
from tskel.comment_types import CommentType
from tskel.file_processor import ExtractionResult, FileProcessor
from tskel.find_rules import CommentTagExtractor
from tskel.language_handlers import LanguageHandler, PythonHandler, create_default_handlers
from tskel.output.relation_formatter import RelationFormatter
from tskel.output.report import ReportBuilder
from tskel.output.diagram_graph import DiagramGraphBuilder
from tskel.processor import ContextGenerator
from tskel.relation.relation_extractor import RelationExtractor
from tskel.relation.relation_models import RelationConfigure, RelationFact
from tskel.relation.relation_syntax import RelationSyntax
from tskel.structure_extractor import StructureExtractor
from tskel.models import ClassDeclaration, MemberDeclaration
from tskel.source_nodes import SourceLineReader, SourceNodeSearch


# Request: remove unnecessary processing -> Test: only used grammars allocate processors, shared across suffix aliases.
@pytest.mark.parametrize('output_format', ['text', 'plantuml', 'mermaid', 'json'])
@pytest.mark.parametrize('selected_lang', [None, 'py3'])
def test_generator_only_creates_processors_for_selected_sources(tmp_path, output_format, selected_lang):
    (tmp_path / 'first.py').write_text('class First: pass\n', encoding='utf-8')
    (tmp_path / 'second.py3').write_text('class Second: pass\n', encoding='utf-8')
    created: list[str] = []

    def factory(handler: LanguageHandler, scopes: set[CommentType]) -> FileProcessor:
        """Record the requested language while creating a real extractor."""
        created.append(handler.extension)
        return FileProcessor(handler, comment_types=scopes, extract_structure=output_format in ('plantuml', 'mermaid'))

    generator = ContextGenerator(create_default_handlers(), selected_lang=selected_lang,
                                 output_format=output_format, file_processor_factory=factory)
    for expected in (['py'], ['py', 'py']):
        result = generator.generate_with_report([str(tmp_path)])
        assert result.processed_file_count == 2
        assert result.class_names == ['First', 'Second']
        assert 'First' in result.document and 'Second' in result.document
        assert created == expected


# Request: remove unnecessary processing -> Test: empty selections do not construct extraction collaborators.
@pytest.mark.parametrize('output_format', ['text', 'plantuml', 'mermaid', 'json'])
def test_generator_empty_selection_does_not_create_processors(tmp_path, output_format):
    (tmp_path / 'ignored.txt').write_text('No supported source files.\n', encoding='utf-8')
    created: list[str] = []

    def factory(handler: LanguageHandler, scopes: set[CommentType]) -> FileProcessor:
        """Record the requested language while creating a real extractor."""
        created.append(handler.extension)
        return FileProcessor(handler, comment_types=scopes, extract_structure=output_format in ('plantuml', 'mermaid'))

    result = ContextGenerator(create_default_handlers(), output_format=output_format,
                              file_processor_factory=factory).generate_with_report([str(tmp_path)])
    assert result.processed_file_count == 0
    assert result.class_names == []
    assert not created


def test_report_consumes_results_without_retaining_the_whole_input():
    references = []

    def results():
        for index in range(20):
            result = ExtractionResult("source.py", [], [], False, [f"Class{index % 3}"], 1024)
            references.append(ref(result))
            assert sum(item() is not None for item in references) <= 2
            yield result

    report, count, names, size = ReportBuilder().build(results())
    assert count == 20
    assert names == ["Class0", "Class1", "Class2"]
    assert size == 20480
    assert report == "Source files: 20 files / 20.00 KB"


def test_relation_formatting_reads_original_lines_without_mutating_them():
    formatter = RelationFormatter()
    structure = ["class Repo:", "  save()", "", ""]
    with patch.object(formatter, "_merge_relation_lines", wraps=formatter._merge_relation_lines) as merge:
        rendered = formatter.format(structure, [], [], RelationConfigure(enable=True))
    assert merge.call_args.args[0] is structure
    assert rendered == structure
    rendered.append("extra")
    assert structure == ["class Repo:", "  save()", "", ""]


def test_relation_normalization_reuses_unchanged_facts_without_mutating_supplied_data():
    handler = PythonHandler()
    syntax = RelationSyntax(handler)
    raw = b"import repo"
    root = handler.get_parser().parse(raw).root_node
    facts = [RelationFact("export", "Repo", 1, 0),
             RelationFact("import", "Repo", 1, 0),
             RelationFact("import", "Repo", 1, 0, expression="import repo"),
             RelationFact("export", "Repo", 1, 0, expression="clear this")]
    with patch.object(syntax, "file_facts", return_value=facts):
        normalized = RelationExtractor(handler, relation_syntax=syntax)._file_facts(root, raw)
    assert normalized[0] is facts[0]
    assert normalized[2] is facts[2]
    assert normalized[1].expression == "import repo"
    assert normalized[3].expression == ""
    assert facts[1].expression == ""
    assert facts[3].expression == "clear this"
    unchanged = [facts[0], facts[2]]
    with patch.object(syntax, "file_facts", return_value=unchanged):
        assert RelationExtractor(handler, relation_syntax=syntax)._file_facts(root, raw) is unchanged


@pytest.mark.parametrize("documentation", [(), ("Field documentation",)])
def test_attribute_metadata_only_clones_when_documentation_changes(documentation):
    handler = PythonHandler()
    extractor = StructureExtractor(handler, set())
    member = MemberDeclaration("LIMIT", is_attribute=True)
    raw = b"class Repo: pass"
    root = handler.get_parser().parse(raw).root_node
    with patch.object(handler, "parse_attributes", return_value=[member]), \
         patch.object(extractor, "_documentation", return_value=documentation):
        result = extractor._attributes(root, raw)[0]
    assert result.documentation == documentation
    assert (result is member) == (not documentation)
    assert member.documentation == ()


@pytest.mark.parametrize(("source", "expected_clones"), [
    ("def save(): pass", 0),
    ("class Repo:\n def save(self): pass", 1),
])
def test_walker_only_clones_declarations_when_method_status_changes(source, expected_clones):
    handler = PythonHandler()
    raw = source.encode()
    with patch("tskel.ast_walker.replace", wraps=replace) as clone:
        lines = AstWalker(handler).walk(handler.get_parser().parse(raw).root_node, raw)
    assert any("def save(" in line for line in lines)
    assert clone.call_count == expected_clones


def test_comment_result_snapshots_stay_independent():
    handler = PythonHandler()
    tags = CommentTagExtractor()
    raw = b"# TODO: keep snapshots independent\n"
    root = handler.get_parser().parse(raw).root_node
    SourceNodeSearch(handler, (tags,)).search(root, SourceLineReader(raw), False)
    snapshot = tags.get_results()
    snapshot.append("caller change")
    assert tags.get_results() == ["L1 - TODO: keep snapshots independent"]
    tags.begin_search(False)
    assert snapshot == ["L1 - TODO: keep snapshots independent", "caller change"]


@pytest.mark.parametrize("enabled", [False, True])
def test_graph_building_does_not_append_inheritance_to_source_facts(enabled):
    handler = PythonHandler()
    raw = b"class Parent: pass\nclass Child(Parent): pass\n"
    root = handler.get_parser().parse(raw).root_node
    structure = StructureExtractor(handler, set()).extract(root, raw)
    facts = RelationExtractor(handler).extract(root, raw)
    result = ExtractionResult("source.py", [], [], False, [], len(raw),
                              relation_facts=facts, structure=structure)
    before = tuple(facts)
    symbols = structure.symbols
    for _ in range(2):
        graph = DiagramGraphBuilder().build([(result, "source.py")], RelationConfigure(enable=enabled))
        assert any(edge.kind == "inheritance" for edge in graph.edges)
        assert tuple(facts) == before
        assert structure.symbols is symbols


@pytest.mark.parametrize("public_only", [False, True])
def test_external_members_update_each_unambiguous_class_once(public_only):
    extractor = StructureExtractor(PythonHandler(), set(), public_only=public_only)
    repo = ClassDeclaration("Repo", "Repo", "class", 0, 10)
    duplicates = [ClassDeclaration("Duplicate", "Duplicate", "class", 11, 20),
                  ClassDeclaration("Duplicate", "Duplicate", "class", 21, 30)]
    members = [("Repo", MemberDeclaration("first")),
               ("Repo", MemberDeclaration("hidden", visibility="private")),
               ("Repo", MemberDeclaration("last")),
               ("Duplicate", MemberDeclaration("ambiguous")),
               ("Missing", MemberDeclaration("unmatched"))]
    with patch("tskel.structure_extractor.replace", wraps=replace) as clone:
        result = extractor._attach_external_members([repo, *duplicates], members)
    assert [member.name for member in result[0].members] == (["first", "last"] if public_only
                                                            else ["first", "hidden", "last"])
    assert clone.call_count == 1
    assert repo.members == ()
    assert result[1] is duplicates[0]
    assert result[2] is duplicates[1]
