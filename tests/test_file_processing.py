# Existing layout assertions cover explicit simple mode; native styles are covered in test_language_styles.py.
import inspect
import os
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from tskel import ContextGenerator, PythonHandler
from tskel.ast_walker import AstWalker
from tskel.comment_extractor import CommentExtractor, CommentNormalizer
from tskel.file_processor import (
    EXCLUDES_DEFAULT,
    FileCollector,
    FileProcessor,
    GitIgnoreMatcher,
    SourcePathFilter,
)
from tskel.find_rules import CommentTagExtractor, FindRule, FindRuleExtractor, FindTarget
from tskel.output.outline_formatter import OutlineFormatter
from tskel.renderers.text_output_renderer import TextOutputRenderer
from tskel.relation.relation_resolver import RelationResolver
from tskel.relation.relation_models import RelationConfigure
from tskel.output.report import ReportBuilder


class TestFileProcessingMetadata(unittest.TestCase):
    def test_file_processor_dispatches_each_node_to_enabled_searchers(self):
        processor = FileProcessor(
            PythonHandler(), style="simple",
            find_rule_extractor=FindRuleExtractor((
                FindRule('todo', 'TODO', re.compile('TODO'), FindTarget.ALL),
            )),
        )
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / 'source.py'
            source_path.write_text('# TODO: note\nvalue = "TODO"\n', encoding='utf-8')
            with patch.object(processor._analyzer._annotator, 'search_node') as annotation_search, \
                    patch.object(processor._analyzer._find_rule_extractor, 'search_node') as find_rules_search:
                processor.process(str(source_path))

        annotation_node_ids = [call.args[0].id for call in annotation_search.call_args_list]
        find_rules_node_ids = [call.args[0].id for call in find_rules_search.call_args_list]
        self.assertTrue(annotation_node_ids)
        self.assertEqual(annotation_node_ids, find_rules_node_ids)

    def test_file_processor_resets_searcher_results_between_files(self):
        processor = FileProcessor(
            PythonHandler(), style="simple",
            find_rule_extractor=FindRuleExtractor((
                FindRule('todo', 'TODO', re.compile('TODO'), FindTarget.ALL),
            )),
        )
        with TemporaryDirectory() as temp_dir:
            first_path = Path(temp_dir) / 'first.py'
            second_path = Path(temp_dir) / 'second.py'
            first_path.write_text('# TODO: first file\n', encoding='utf-8')
            second_path.write_text('value = 1\n', encoding='utf-8')
            first_result = processor.process(str(first_path))
            second_result = processor.process(str(second_path))

        self.assertEqual(first_result.comment_tags, ['L1 - TODO: first file'])
        self.assertEqual(second_result.comment_tags, [])
        self.assertEqual(first_result.find_results[0].matches[0].text, 'TODO')
        self.assertEqual(second_result.find_results[0].matches, ())

    def test_disabled_searchers_skip_node_traversal(self):
        processor = FileProcessor(PythonHandler(), style="simple", annotator=CommentTagExtractor(enabled=False))
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / 'source.py'
            source_path.write_text('# TODO: hidden\nvalue = 1\n', encoding='utf-8')
            with patch.object(
                processor._analyzer._node_search,
                '_classify_sources',
                wraps=processor._analyzer._node_search._classify_sources,
            ) as classify_sources:
                result = processor.process(str(source_path))
        classify_sources.assert_not_called()
        self.assertFalse(result.comment_tags)
        self.assertFalse(result.find_results)

    def test_file_processor_returns_structured_metadata(self):
        source = "class Calculator:\n    pass\n"
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / 'calculator.py'
            source_path.write_text(source, encoding='utf-8')
            expected_size = source_path.stat().st_size

            result = FileProcessor(PythonHandler(), style="simple").process(str(source_path))

        self.assertEqual(result.file_name, 'calculator.py')
        self.assertEqual(result.class_names, ['Calculator'])
        self.assertEqual(result.size_bytes, expected_size)
        self.assertTrue(result.structure_lines)
        self.assertFalse(result.comment_tags)


class TestDependencyInjection(unittest.TestCase):
    def test_comment_tags_header_is_defined_by_extractor(self):
        lines = TextOutputRenderer(OutlineFormatter(), RelationResolver(), RelationConfigure()).format_file_block(
            'sample.py', [], ['L1 - TODO: review'], False,
        )

        self.assertEqual(CommentTagExtractor.SECTION_TITLE, 'Comment Tags')
        self.assertIn(f'### {CommentTagExtractor.SECTION_TITLE}\n', lines)

    def test_context_generator_accepts_collaborators(self):
        handler = PythonHandler()
        formatter = OutlineFormatter()
        collector = FileCollector([handler])
        report_builder = ReportBuilder()
        processor_factory = lambda current_handler, include_comments: FileProcessor(
            current_handler, style="simple",
            include_comments=include_comments,
        )

        self.assertIn('outline_formatter', inspect.signature(ContextGenerator).parameters)
        self.assertIn('collector', inspect.signature(ContextGenerator).parameters)
        self.assertIn(
            'file_processor_factory',
            inspect.signature(ContextGenerator).parameters,
        )
        generator = ContextGenerator(
            [handler], style="simple",
            outline_formatter=formatter,
            collector=collector,
            report_builder=report_builder,
            file_processor_factory=processor_factory,
        )

        self.assertIs(generator._output_renderer._outline_formatter, formatter)
        self.assertIs(generator._collector, collector)
        self.assertIs(generator._report_builder, report_builder)
        self.assertIs(generator._file_processor_factory, processor_factory)

    def test_file_processor_accepts_walker_and_annotator(self):
        handler = PythonHandler()
        walker = AstWalker(handler, style="simple")
        annotator = CommentTagExtractor()

        self.assertIn('walker', inspect.signature(FileProcessor).parameters)
        self.assertIn('annotator', inspect.signature(FileProcessor).parameters)
        processor = FileProcessor(handler, style="simple", walker=walker, annotator=annotator)

        self.assertIs(processor._analyzer._walker, walker)
        self.assertIs(processor._analyzer._annotator, annotator)

    def test_ast_walker_accepts_comment_extractor(self):
        handler = PythonHandler()
        comment_extractor = CommentExtractor()

        self.assertIn('comment_extractor', inspect.signature(AstWalker).parameters)
        walker = AstWalker(
            handler, style="simple",
            include_comments=True,
            comment_extractor=comment_extractor,
        )

        self.assertIs(walker._comment_extractor, comment_extractor)

    def test_disabled_comment_scope_keeps_injected_extractor_inactive(self):
        handler = PythonHandler()
        comment_extractor = Mock(spec=CommentExtractor)
        walker = AstWalker(handler, style="simple", comment_extractor=comment_extractor)
        source = b'# TODO: note\ndef run():\n    return 1\n'
        root = handler.get_parser().parse(source).root_node

        self.assertIs(walker._comment_extractor, comment_extractor)
        self.assertEqual(walker.walk(root, source), ['run()'])
        comment_extractor.extract.assert_not_called()
        comment_extractor.format_text.assert_not_called()

    def test_comment_extractor_accepts_normalizer(self):
        normalizer = CommentNormalizer()

        self.assertIn('normalizer', inspect.signature(CommentExtractor).parameters)
        extractor = CommentExtractor(normalizer=normalizer)

        self.assertIs(extractor._normalizer, normalizer)

    def test_file_collector_accepts_filters_and_matcher_factory(self):
        handler = PythonHandler()
        path_filter = SourcePathFilter()
        matcher_factory = GitIgnoreMatcher

        self.assertIn('path_filter', inspect.signature(FileCollector).parameters)
        self.assertIn(
            'git_ignore_matcher_factory',
            inspect.signature(FileCollector).parameters,
        )
        collector = FileCollector(
            [handler],
            path_filter=path_filter,
            git_ignore_matcher_factory=matcher_factory,
        )

        self.assertIs(collector._path_filter, path_filter)
        self.assertIs(collector._git_ignore_matcher_factory, matcher_factory)


class TestSourcePathFilter(unittest.TestCase):
    def test_user_pattern_matches_nested_path(self):
        path_filter = SourcePathFilter(excludes=[r'abc/xyz\.py$'])

        self.assertFalse(path_filter.is_path_allowed('/project/abc/xyz.py', '/project'))

    def test_user_pattern_does_not_match_partial_directory_name(self):
        path_filter = SourcePathFilter(excludes=[r'(^|/)abc(/|$)'])

        self.assertTrue(path_filter.is_path_allowed('/project/abc-extra/xyz.py', '/project'))

    def test_default_pattern_excludes_build_directory(self):
        path_filter = SourcePathFilter()

        self.assertFalse(path_filter.is_path_allowed('/project/build/output.py', '/project'))

    def test_excludes_default_anchor_egg_info_and_init_paths(self):
        path_filter = SourcePathFilter()

        self.assertFalse(
            path_filter.is_path_allowed('/project/.egg-info/PKG-INFO', '/project')
        )
        self.assertTrue(
            path_filter.is_path_allowed('/project/package.egg-info/PKG-INFO', '/project')
        )
        self.assertFalse(path_filter.is_path_allowed('/project/src/__init__.py', '/project'))
        self.assertTrue(path_filter.is_path_allowed('/project/src/package__init__.py', '/project'))

    def test_python_exclude_pattern_matches_exact_eggs_metadata_names(self):
        python_pattern = next(
            re.compile(pattern)
            for pattern in EXCLUDES_DEFAULT
            if '__pycache__' in pattern
        )

        self.assertIsNotNone(python_pattern.search('.eggs/'))
        self.assertIsNotNone(python_pattern.search('.egg-info/'))
        self.assertIsNone(python_pattern.search('package.egg-info/'))
        self.assertIsNone(python_pattern.search('.eggs-info/'))

    def test_filter_patterns_are_combined_with_or(self):
        path_filter = SourcePathFilter(filters=[r'\.(py|php)$', r'\.(js|ts)$'])

        self.assertTrue(path_filter.is_path_allowed('/project/first.py', '/project'))
        self.assertTrue(path_filter.is_path_allowed('/project/second.py', '/project'))
        self.assertFalse(path_filter.is_path_allowed('/project/other.txt', '/project'))

    def test_matching_filter_takes_precedence_over_exclude(self):
        path = '/project/src/selected.py'
        pattern = r'src/selected\.py$'
        self.assertFalse(SourcePathFilter(excludes=[pattern]).is_path_allowed(path, '/project'))

        path_filter = SourcePathFilter(excludes=[pattern], filters=[pattern])

        self.assertTrue(path_filter.is_path_allowed(path, '/project'))

    def test_filter_can_override_default_excluded_path(self):
        path_filter = SourcePathFilter(filters=[r'build/generated\.py$'])

        self.assertTrue(path_filter.is_path_allowed('/project/build/generated.py', '/project'))

    def test_filter_and_exclude_patterns_match_paths_relative_to_root(self):
        base_path = '/workspace/src/project'
        selected_path = f'{base_path}/src/selected.py'
        filtered_path = SourcePathFilter(filters=[r'^src/selected\.py$'])
        excluded_path = SourcePathFilter(excludes=[r'^generated/'])

        self.assertTrue(filtered_path.is_path_allowed(selected_path, base_path))
        self.assertFalse(
            excluded_path.is_path_allowed(f'{base_path}/generated/output.py', base_path)
        )
        self.assertTrue(
            excluded_path.is_path_allowed(f'{base_path}/src/generated/output.py', base_path)
        )

    def test_disable_excludes_default_keeps_configured_excludes(self):
        path_filter = SourcePathFilter(
            excludes=[r'custom(/|$)'],
            disable_excludes_default=True,
        )

        self.assertTrue(path_filter.is_path_allowed('/project/build/output.py', '/project'))
        self.assertFalse(path_filter.is_path_allowed('/project/custom/output.py', '/project'))

    def test_excludes_default_cover_configured_artifact_paths(self):
        artifact_paths = {
            'JavaScript': '/project/node_modules/package/index.js',
            'TypeScript': '/project/.next/cache/output.ts',
            'PHP': '/project/vendor/autoload.php',
            'Go': '/project/vendor/package/main.go',
            'Python': '/project/__pycache__/module.py',
            'Ruby': '/project/.bundle/config',
        }
        path_filter = SourcePathFilter()

        for language, path in artifact_paths.items():
            with self.subTest(language=language):
                self.assertFalse(path_filter.is_path_allowed(path, '/project'))


class TestFileCollectorFilters(unittest.TestCase):
    def test_filters_are_relative_to_each_input_root(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            paths = [root / 'dir1', root / 'dir2']
            expected_files = []
            for directory in paths:
                directory.mkdir()
                selected_path = directory / 'selected.py'
                selected_path.write_text('class Selected: pass\n', encoding='utf-8')
                (directory / 'other.py').write_text('class Other: pass\n', encoding='utf-8')
                expected_files.append(str(selected_path))

            files = FileCollector([PythonHandler()], filters=[r'^selected\.py$']).collect(
                [str(path) for path in paths]
            )

        self.assertEqual(files, expected_files)

    def test_gitignore_rules_are_local_to_each_input_root(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            paths = [root / 'dir1', root / 'dir2']
            for directory in paths:
                directory.mkdir()
                (directory / 'first.py').write_text('class First: pass\n', encoding='utf-8')
                (directory / 'second.py').write_text('class Second: pass\n', encoding='utf-8')
            (paths[0] / '.gitignore').write_text('first.py\n', encoding='utf-8')
            (paths[1] / '.gitignore').write_text('second.py\n', encoding='utf-8')

            files = FileCollector([PythonHandler()]).collect([str(path) for path in paths])

        self.assertEqual(files, [str(paths[0] / 'second.py'), str(paths[1] / 'first.py')])

    def test_collect_rejects_invalid_paths_lists(self):
        for paths in ([], [''], ['   ']):
            with self.subTest(paths=paths), self.assertRaisesRegex(ValueError, 'paths'):
                FileCollector([PythonHandler()]).collect(paths)

    def test_relative_path_is_computed_once_per_non_root_walk_directory(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            nested = root / 'nested'
            nested.mkdir()
            for source_path in (root / 'first.py', root / 'second.py', nested / 'third.py'):
                source_path.write_text('class Example: pass\n', encoding='utf-8')
            collector = FileCollector([PythonHandler()], disable_gitignore=True)

            with patch(
                'tskel.file_processor.os.path.relpath',
                wraps=os.path.relpath,
            ) as relative_path:
                files = collector.collect([str(root)])

        self.assertEqual(len(files), 3)
        self.assertEqual(relative_path.call_count, 1)

    def test_filters_are_relative_to_collection_target(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / 'src'
            source_directory = root / 'src'
            source_directory.mkdir(parents=True)
            selected_path = source_directory / 'selected.py'
            unselected_path = root / 'other.py'
            selected_path.write_text('class Selected: pass\n', encoding='utf-8')
            unselected_path.write_text('class Other: pass\n', encoding='utf-8')
            collector = FileCollector(
                [PythonHandler()],
                filters=[r'^src/.*\.py$'],
            )

            selected_files = collector.collect([str(root)])

        self.assertEqual(selected_files, [str(selected_path)])

    def test_excludes_apply_to_explicit_file_targets(self):
        with TemporaryDirectory() as temp_dir:
            excluded_path = Path(temp_dir) / 'generated.py'
            excluded_path.write_text('class Generated: pass\n', encoding='utf-8')
            collector = FileCollector(
                [PythonHandler()],
                exclude_regex=[r'^generated\.py$'],
            )

            selected_files = collector.collect([str(excluded_path)])

        self.assertEqual(selected_files, [])

    def test_context_generator_can_disable_excludes_default(self):
        with TemporaryDirectory() as temp_dir:
            build_directory = Path(temp_dir) / 'build'
            build_directory.mkdir()
            generated_path = build_directory / 'generated.py'
            generated_path.write_text('class Generated: pass\n', encoding='utf-8')

            result = ContextGenerator(
                [PythonHandler()], style="simple",
                disable_excludes_default=True,
            ).generate_with_report([temp_dir])

        self.assertEqual(result.processed_file_count, 1)
        self.assertIn('build', result.document)

    def test_filters_apply_to_explicit_file_targets(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            selected_path = root / 'selected.py'
            unselected_path = root / 'other.py'
            selected_path.write_text('class Selected: pass\n', encoding='utf-8')
            unselected_path.write_text('class Unselected: pass\n', encoding='utf-8')
            collector = FileCollector(
                [PythonHandler()],
                filters=[r'selected\.py$'],
            )

            selected_files = collector.collect([str(selected_path)])
            unselected_files = collector.collect([str(unselected_path)])

        self.assertEqual(selected_files, [str(selected_path)])
        self.assertEqual(unselected_files, [])

    def test_filter_can_select_a_file_under_a_default_excluded_directory(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            build_directory = root / 'build'
            build_directory.mkdir()
            selected_path = build_directory / 'generated.py'
            unselected_path = build_directory / 'other.py'
            selected_path.write_text('class Selected: pass\n', encoding='utf-8')
            unselected_path.write_text('class Other: pass\n', encoding='utf-8')

            files = FileCollector(
                [PythonHandler()],
                filters=[r'build/generated\.py$'],
            ).collect([str(root)])

        self.assertEqual(files, [str(selected_path)])

    def test_extension_aliases_and_selected_lang_override_work_for_discovery_and_explicit_files(self):
        from tskel.language_handlers import create_default_handlers

        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / 'script.py3').write_text('class PyThree:\n    def run(self): pass\n', encoding='utf-8')
            (root / 'component.jsx').write_text('class JsxComp {\n  render() {}\n}\n', encoding='utf-8')
            (root / 'page.xhtml').write_text('<div>xhtml</div>\n', encoding='utf-8')
            (root / 'header.h').write_text('class CppHeader {\npublic:\n  void check();\n};\n', encoding='utf-8')
            (root / 'ignored.scss').write_text('$color: red;\n', encoding='utf-8')

            all_result = ContextGenerator(create_default_handlers(), style="simple").generate_with_report([str(root)])
            cpp_result = ContextGenerator(
                create_default_handlers(), style="simple",
                selected_lang='cpp',
            ).generate_with_report([str(root / 'header.h'), str(root / 'ignored.scss')])

        self.assertEqual(all_result.processed_file_count, 4)
        self.assertIn('class PyThree:', all_result.document)
        self.assertIn('class JsxComp:', all_result.document)
        self.assertIn('page.xhtml', all_result.document)
        self.assertNotIn('ignored.scss', all_result.document)
        self.assertEqual(cpp_result.processed_file_count, 1)
        self.assertIn('class CppHeader:', cpp_result.document)
        self.assertIn('[public] check(): void', cpp_result.document)
        self.assertEqual(cpp_result.class_names, ['CppHeader'])
