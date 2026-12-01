"""Exercise constructor alternatives through real parsing and generation."""

import inspect
import json
import os
from pathlib import Path

import pytest
from tree_sitter import Node

from tskel import ContextGenerator, PythonHandler, Segment
from tskel.comment_extractor import CommentExtractor, CommentNormalizer
from tskel.comment_types import CommentType
from tskel.file_processor import ExtractionResult, FileProcessor
from tskel.find_rules import CommentTagExtractor
from tskel.output.diagram_graph import DiagramGraphBuilder
from tskel.output.outline_formatter import OutlineFormatter
from tskel.renderers.text_output_renderer import TextOutputRenderer
from tskel.renderers.json_output_renderer import JsonOutputRenderer
from tskel.renderers.diagram_output_renderer import DiagramOutputRenderer
from tskel.output.diagram_notation import MermaidNotation, PlantUmlNotation
from tskel.output.diagram_models import DiagramGraph
from tskel.relation.relation_extractor import RelationExtractor
from tskel.relation.relation_models import DisplayRelation, RelationConfigure, RelationFact
from tskel.relation.relation_resolver import RelationResolver
from tskel.relation.relation_syntax import RelationSyntax
from tskel.source_nodes import SourceLineReader, SourceNodeSearch
from tskel.structure_extractor import StructureExtractor
from tskel.models import ClassDeclaration, FileStructure


@pytest.mark.parametrize('separator', ['/', '\\'])
def test_native_source_path_identity_across_output_consumers(monkeypatch, separator):
    """Model native separators without requiring POSIX-only filenames on Windows."""
    monkeypatch.setattr(os, 'sep', separator)
    source_path = r'pkg\sample.py'
    expected_path = source_path.replace(separator, '/')
    settings = RelationConfigure(enable=True)
    resolver = RelationResolver()
    result = ExtractionResult(
        source_path, ['class Repo:'], [], False, ['Repo'], 0,
        relation_facts=[RelationFact('creation', 'Repo', 1, 0, '<module>', target_is_type=True)],
        structure=FileStructure(
            classes=(ClassDeclaration('Repo', 'Repo', 'class', 0, 20),),
            documentation=('Module documentation',),
        ),
    )
    extracted = [(result, source_path)]

    relations = resolver.resolve([(source_path, result.relation_facts)])
    assert set(relations) == {expected_path}
    graph_builder = DiagramGraphBuilder(resolver)
    graph = graph_builder.build(extracted, settings)
    assert [node.path for node in graph.nodes] == [expected_path]
    assert set(graph.documentation) == {expected_path}
    assert graph_builder.partition(graph, {source_path}) == graph

    formatter = OutlineFormatter()
    document, _partitions = JsonOutputRenderer(resolver, settings).render(extracted, Segment.NONE, '')
    assert json.loads(document)['files'][0]['path'] == expected_path
    renderer = TextOutputRenderer(formatter, resolver, settings)
    expected_block = renderer.format_file_block(
        source_path, result.structure_lines, [], False,
        relations=relations[expected_path], relation_settings=settings,
    )
    assert renderer.render(extracted, Segment.NONE, '')[0] == renderer.format_document([expected_block])


@pytest.mark.parametrize('separator', ['/', '\\'])
def test_partition_links_use_only_native_path_separators(monkeypatch, separator):
    """Keep literal POSIX backslashes while normalizing native Windows separators."""
    monkeypatch.setattr(os, 'sep', separator)
    prefix = r'context\archive'
    partition = r'nested\part.txt'
    renderer = TextOutputRenderer(OutlineFormatter(), RelationResolver(), RelationConfigure())

    index = renderer.format_partition_index([(partition, [])], path_prefix=prefix)

    expected_link = prefix.replace(separator, '/') + '/' + partition.replace(separator, '/')
    assert f']({expected_link})' in index

    result = ExtractionResult('sample.py', [], [], False, [], 0)
    for notation, extension in [(PlantUmlNotation(), '.puml'), (MermaidNotation(), '.mmd')]:
        renderer = DiagramOutputRenderer(DiagramGraphBuilder(), notation, RelationConfigure(), extension)
        document, partitions = renderer.render([(result, 'sample.py')], Segment.DEPTH_1, prefix)
        assert len(partitions) == 1
        assert prefix.replace(separator, '/') + '/_root' + extension in document


class RecordingResolver(RelationResolver):
    """Record real resolution calls without replacing their behavior."""

    def __init__(self) -> None:
        self.calls = 0

    def __bool__(self) -> bool:
        return False

    def resolve(self, files: list[tuple[str, list[RelationFact]]]) -> dict[str, list[DisplayRelation]]:
        """Count resolution requests before performing normal association."""
        self.calls += 1
        return super().resolve(files)


class RecordingGraphBuilder(DiagramGraphBuilder):
    """Record graph building and partitioning using the real implementation."""

    def __init__(self) -> None:
        super().__init__()
        self.builds = 0
        self.partitions = 0

    def __bool__(self) -> bool:
        return False

    def build(self, files: list[tuple[ExtractionResult, str]], settings: RelationConfigure) -> DiagramGraph:
        """Count graph builds before delegating to the real builder."""
        self.builds += 1
        return super().build(files, settings)

    def partition(self, graph: DiagramGraph, paths: set[str]) -> DiagramGraph:
        """Count partitions before applying the normal graph filter."""
        self.partitions += 1
        return super().partition(graph, paths)


class PrefixNormalizer(CommentNormalizer):
    """Make the selected documentation policy visible in extracted data."""

    def normalize(self, comment_text: str) -> list[str]:
        return ["selected: " + line for line in super().normalize(comment_text)]


class SelectedComments(CommentExtractor):
    def __bool__(self) -> bool:
        return False


class RecordingStructure(StructureExtractor):
    """Record real structured extraction calls."""

    def __init__(self, handler: PythonHandler) -> None:
        super().__init__(handler, set())
        self.calls = 0

    def __bool__(self) -> bool:
        return False

    def extract(self, root: Node, source: bytes) -> FileStructure:
        """Count calls before extracting source declarations."""
        self.calls += 1
        return super().extract(root, source)


class RecordingRelations(RelationExtractor):
    """Record real relation extraction calls."""

    def __init__(self, handler: PythonHandler) -> None:
        super().__init__(handler)
        self.calls = 0

    def __bool__(self) -> bool:
        return False

    def extract(self, root: Node, source: bytes) -> list[RelationFact]:
        """Count calls before extracting relation evidence."""
        self.calls += 1
        return super().extract(root, source)


class RecordingSearch(SourceNodeSearch):
    """Record calls while dispatching to the actual selected searchers."""

    def __init__(self, handler: PythonHandler, tags: CommentTagExtractor) -> None:
        super().__init__(handler, (tags,))
        self.calls = 0

    def __bool__(self) -> bool:
        return False

    def search(self, root: Node, reader: SourceLineReader, has_error: bool) -> None:
        """Count dispatch calls before visiting source nodes."""
        self.calls += 1
        super().search(root, reader, has_error)


def _assert_parameter(target: type, name: str) -> None:
    assert name in inspect.signature(target).parameters, f"Constructor injection missing: {target.__name__}.{name}"


def _source(root: Path) -> Path:
    """Write a source fixture without executing its declarations."""
    path = root / "source.py"
    path.write_text("class Repo: pass\nclass Client:\n def run(self): return Repo()\n", encoding="utf-8")
    return path


# Request: Refactor constructor injection -> use and reuse the selected resolver.
@pytest.mark.parametrize("output_format", ["text", "plantuml", "mermaid"])
def test_generator_reuses_selected_resolver(tmp_path, output_format):
    _assert_parameter(ContextGenerator, "relation_resolver")
    resolver = RecordingResolver()
    generator = ContextGenerator([PythonHandler()], relation=RelationConfigure(enable=True),
                                 output_format=output_format, relation_resolver=resolver)
    source = _source(tmp_path)
    first = generator.generate([str(source)])
    assert first == generator.generate([str(source)])
    assert "new Repo" in first if output_format == "text" else "create_instance" in first
    assert resolver.calls == 2


# Request: Refactor constructor injection -> graph defaults and alternatives share resolution.
def test_graph_builder_uses_selected_resolver(tmp_path):
    _assert_parameter(DiagramGraphBuilder, "resolver")
    path = _source(tmp_path)
    result = FileProcessor(PythonHandler(), extract_structure=True,
                           relation=RelationConfigure(enable=True)).process(str(path))
    resolver = RecordingResolver()
    builder = DiagramGraphBuilder(resolver=resolver)
    for _ in range(2):
        graph = builder.build([(result, "source.py")], RelationConfigure(enable=True))
        assert len(graph.edges) == 1
    assert resolver.calls == 2


# Request: Refactor constructor injection -> partitions use the same selected builder.
@pytest.mark.parametrize("output_format", ["plantuml", "mermaid"])
def test_generator_reuses_selected_graph_builder(tmp_path, output_format):
    _assert_parameter(ContextGenerator, "diagram_graph_builder")
    builder = RecordingGraphBuilder()
    generator = ContextGenerator([PythonHandler()], output_format=output_format, diagram_graph_builder=builder)
    source = _source(tmp_path)
    for _ in range(2):
        result = generator.generate_with_report([str(source)], segment=1)
        assert len(result.partitions) == 1
    assert builder.builds == 2
    assert builder.partitions == 2


# Request: Refactor constructor injection -> a selected comment policy handles docstrings too.
def test_structure_extractor_uses_selected_comment_policy():
    _assert_parameter(StructureExtractor, "comment_extractor")
    handler = PythonHandler()
    raw = b'class Repo:\n """Stored values."""\n def save(self):\n  """Save a value."""\n  pass\n'
    comments = SelectedComments(normalizer=PrefixNormalizer())
    extractor = StructureExtractor(handler, {CommentType.ALL}, comment_extractor=comments)
    result = extractor.extract(handler.get_parser().parse(raw).root_node, raw)
    assert result.classes[0].documentation == ("selected: Stored values.",)
    assert result.classes[0].members[0].documentation == ("selected: Save a value.",)


# Request: Refactor constructor injection -> disabled stages stay disabled with supplied alternatives.
@pytest.mark.parametrize("enabled", [False, True])
def test_processor_uses_selected_extraction_stages(tmp_path, enabled):
    _assert_parameter(FileProcessor, "relation_extractor")
    _assert_parameter(FileProcessor, "structure_extractor")
    handler = PythonHandler()
    relations = RecordingRelations(handler)
    structure = RecordingStructure(handler)
    processor = FileProcessor(handler, relation=RelationConfigure(enable=enabled), extract_structure=enabled,
                              relation_extractor=relations, structure_extractor=structure)
    path = _source(tmp_path)
    for _ in range(2):
        result = processor.process(str(path))
        assert bool(result.structure.classes) == enabled
    assert relations.calls == (2 if enabled else 0)
    assert structure.calls == (2 if enabled else 0)


# Request: Refactor constructor injection -> the selected dispatcher uses supplied searchers.
def test_processor_uses_selected_node_search(tmp_path):
    _assert_parameter(FileProcessor, "node_search")
    handler = PythonHandler()
    tags = CommentTagExtractor()
    search = RecordingSearch(handler, tags)
    processor = FileProcessor(handler, annotator=tags, node_search=search)
    path = tmp_path / "source.py"
    path.write_text("# TODO: selected dispatcher\nclass Repo: pass\n", encoding="utf-8")
    assert processor.process(str(path)).comment_tags == ["L1 - TODO: selected dispatcher"]
    assert search.calls == 1


# Request: Constructor defaults must be valid -> honor the processor's public-only setting.
@pytest.mark.parametrize("public_only", [False, True])
def test_default_walker_honors_processor_visibility(tmp_path, public_only):
    path = tmp_path / "source.py"
    path.write_text("class Repo:\n def save(self): pass\n def _hidden(self): pass\n", encoding="utf-8")
    result = FileProcessor(PythonHandler(), public_only=public_only).process(str(path))
    output = "\n".join(result.structure_lines)
    assert "save(" in output
    assert ("_hidden(" in output) == (not public_only)


class SelectedRelationSyntax(RelationSyntax):
    """Add selected import evidence while exercising real grammar readers."""

    def __init__(self, handler: PythonHandler) -> None:
        super().__init__(handler)
        self.calls = 0

    def __bool__(self) -> bool:
        return False

    def file_facts(self, node: Node, source: bytes) -> list[RelationFact]:
        """Record requests and add one import at the source root."""
        self.calls += 1
        facts = super().file_facts(node, source)
        if node.parent is None:
            facts.append(RelationFact("import", "Selected", 1, 0, binding="Selected", module="selected"))
        return facts


@pytest.mark.parametrize("structured", [False, True])
def test_extractors_reuse_supplied_relation_syntax(structured):
    handler = PythonHandler()
    syntax = SelectedRelationSyntax(handler)
    if structured:
        extractor = StructureExtractor(handler, set(), relation_syntax=syntax)
    else:
        extractor = RelationExtractor(handler, relation_syntax=syntax)
    raw = b"from repo import Repo\nclass Client: pass\n"
    root = handler.get_parser().parse(raw).root_node
    for _ in range(2):
        result = extractor.extract(root, raw)
        facts = result.symbols if structured else result
        assert any(fact.kind == "import" and fact.module == "selected" for fact in facts)
        assert any(fact.kind == "import" and fact.module == "repo" for fact in facts)
    assert syntax.calls >= 2


class SelectedDiagramNotation(PlantUmlNotation):
    """Mark real renders so custom formatting is visible in every document."""

    def __init__(self) -> None:
        super().__init__(style="python")
        self.calls = 0

    def __bool__(self) -> bool:
        return False

    def render(self, graph: DiagramGraph, links: tuple[str, ...] = (), overview: bool = False) -> str:
        """Count renders before applying the selected presentation."""
        self.calls += 1
        return super().render(graph, links, overview).replace("@startuml", "@startuml\n' selected")


@pytest.mark.parametrize("output_format", ["plantuml", "mermaid"])
def test_generator_reuses_supplied_diagram_notation(tmp_path, output_format):
    formatter = SelectedDiagramNotation()
    generator = ContextGenerator([PythonHandler()], output_format=output_format, diagram_notation=formatter)
    source = _source(tmp_path)
    for _ in range(2):
        assert "' selected" in generator.generate([str(source)])
        result = generator.generate_with_report([str(source)], segment=1)
        assert "' selected" in result.document
        assert len(result.partitions) == 1
        assert "' selected" in result.partitions[0].document
    assert formatter.calls == 6


def test_text_output_does_not_use_supplied_diagram_notation(tmp_path):
    formatter = SelectedDiagramNotation()
    generator = ContextGenerator([PythonHandler()], diagram_notation=formatter)
    result = generator.generate_with_report([str(_source(tmp_path))])
    assert "class Repo" in result.document
    assert "@startuml" not in result.document
    assert formatter.calls == 0


@pytest.mark.parametrize("target", [ContextGenerator, StructureExtractor, RelationExtractor, RelationSyntax,
                                   FileProcessor, SourceNodeSearch])
def test_required_dependencies_have_no_default(target):
    parameters = inspect.signature(target).parameters
    name = "handlers" if target is ContextGenerator else "handler"
    assert parameters[name].default is inspect.Parameter.empty
    if target is SourceNodeSearch:
        assert parameters["searchers"].default is inspect.Parameter.empty


def _output_renderer(output_format):
    settings = RelationConfigure()
    resolver = RelationResolver()
    if output_format == 'text':
        return TextOutputRenderer(OutlineFormatter(), resolver, settings)
    if output_format == 'json':
        return JsonOutputRenderer(resolver, settings)
    notation = PlantUmlNotation() if output_format == 'plantuml' else MermaidNotation()
    extension = '.puml' if output_format == 'plantuml' else '.mmd'
    return DiagramOutputRenderer(DiagramGraphBuilder(resolver), notation, settings, extension)


# Request: Preserve whole-output customization through the common renderer contract.
@pytest.mark.parametrize('output_format', ['text', 'json', 'plantuml', 'mermaid'])
@pytest.mark.parametrize('with_report', [False, True])
def test_generator_uses_injected_output_renderer(tmp_path, monkeypatch, output_format, with_report):
    source = _source(tmp_path)
    renderer = _output_renderer(output_format)
    original = renderer.render
    rendered = []

    def selected(*args, **kwargs):
        document, partitions = original(*args, **kwargs)
        rendered.append(document)
        if output_format == 'json':
            value = json.loads(document)
            value['application_marker'] = 'selected'
            document = json.dumps(value)
        else:
            document += '\n# selected'
        return document, partitions

    monkeypatch.setattr(renderer, 'render', selected)
    generator = ContextGenerator([PythonHandler()], output_format=output_format, output_renderer=renderer)
    assert generator._output_renderer is renderer
    if with_report:
        generation = generator.generate_with_report([str(source)])
        document = generation.document
        assert generation.processed_file_count == 1
        assert generation.class_names == ['Repo', 'Client']
    else:
        document = generator.generate([str(source)])

    assert len(rendered) == 1
    if output_format == 'json':
        value = json.loads(document)
        assert value['application_marker'] == 'selected'
        assert value['files'][0]['class_names'] == ['Repo', 'Client']
    else:
        if output_format == 'text':
            assert 'class Repo' in document
        elif output_format == 'plantuml':
            assert 'class "Repo"' in document and '@enduml' in document
        else:
            assert '["Repo"]' in document and document.startswith('classDiagram')
        assert document.endswith('# selected')


# Request: Preserve custom formatter behavior on partition documents and their index.
def test_segmented_text_preserves_injected_document_prefix(tmp_path, monkeypatch):
    source = _source(tmp_path)
    renderer = _output_renderer('text')
    original = renderer.format_document

    def selected(blocks):
        return '# Application\n' + original(blocks)

    monkeypatch.setattr(renderer, 'format_document', selected)
    result = ContextGenerator([PythonHandler()], output_renderer=renderer).generate_with_report([str(source)], segment=1)

    assert result.document.startswith('# Application\n\n\n### Directory Index\n')
    assert result.partitions[0].document.startswith('# Application\n## ')
    assert 'class Repo' in result.partitions[0].document
    assert result.processed_file_count == 1


# Request: Scope outline formatting to text while JSON uses detached declarations.
@pytest.mark.parametrize('output_format', ['text', 'json'])
@pytest.mark.parametrize('with_report', [False, True])
def test_only_text_uses_outline_formatter(tmp_path, monkeypatch, output_format, with_report):
    formatter = OutlineFormatter()
    original = formatter.format_body
    calls = []

    def selected(*args, **kwargs):
        lines = original(*args, **kwargs)
        calls.append(lines)
        return [*lines, '# shared outline']

    monkeypatch.setattr(formatter, 'format_body', selected)
    generator = ContextGenerator([PythonHandler()], output_format=output_format, outline_formatter=formatter)
    source = _source(tmp_path)
    document = (generator.generate_with_report([str(source)]).document if with_report
                else generator.generate([str(source)]))
    if output_format == 'json':
        assert calls == []
        value = json.loads(document)['files'][0]
        assert [item['name'] for item in value['declarations']] == ['Repo', 'Client']
    else:
        assert len(calls) == 1
        assert document.endswith('# shared outline')
        assert 'class Repo' in document


# Request: The injected renderer owns validation even when selected through another format.
@pytest.mark.parametrize('output_format', ['text', 'json', 'plantuml', 'mermaid'])
def test_injected_renderer_validates_before_source_reads(tmp_path, output_format):
    renderer = _output_renderer('json')
    generator = ContextGenerator([PythonHandler()], output_format=output_format, output_renderer=renderer)
    with pytest.raises(ValueError, match='JSON output does not support segmented output'):
        generator.generate_with_report([str(tmp_path / 'missing.py')], segment=1)
    assert list(tmp_path.iterdir()) == []


# Request: The selected implementation declares which extraction data it needs.
def test_injected_renderer_controls_structure_extraction(tmp_path):
    renderer = _output_renderer('plantuml')
    generator = ContextGenerator([PythonHandler()], output_renderer=renderer)
    result = generator.generate_with_report([str(_source(tmp_path))], segment=1)
    assert result.document.startswith('@startuml')
    assert len(result.partitions) == 1
    assert 'class "Repo"' in result.partitions[0].document
    assert result.partitions[0].class_names == ['Repo', 'Client']
    assert result.class_names == ['Repo', 'Client']
