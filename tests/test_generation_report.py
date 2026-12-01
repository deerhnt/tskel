import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

import pytest

from tskel import ContextGenerator, GeneratorConfig, PythonHandler, Segment, create_generator
from tskel.output.report import ReportBuilder


class TestGenerationReport(unittest.TestCase):
    def test_mixed_file_and_directory_paths_preserve_input_order(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / 'single.py'
            source.write_text('class Single: pass\n', encoding='utf-8')
            directory = root / 'dir1'
            directory.mkdir()
            (directory / 'sample.py').write_text('class Other: pass\n', encoding='utf-8')

            result = ContextGenerator([PythonHandler()]).generate_with_report([str(source), str(directory)])

        self.assertEqual(result.class_names, ['Single', 'Other'])
        self.assertEqual(result.processed_file_count, 2)
        self.assertIn('## single.py', result.document)
        self.assertIn('## dir1/sample.py', result.document)

    def test_multiple_paths_use_common_base(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            paths = [root / 'dir1', root / 'dir2']
            for directory, name in zip(paths, ['First', 'Second']):
                directory.mkdir()
                (directory / 'sample.py').write_text(f'class {name}: pass\n', encoding='utf-8')
            generator = ContextGenerator([PythonHandler()])
            result = generator.generate_with_report([str(path) for path in paths])
            self.assertEqual(generator.generate([str(path) for path in paths]), result.document)

        self.assertEqual(result.processed_file_count, 2)
        self.assertEqual(result.class_names, ['First', 'Second'])
        self.assertIn('## dir1/sample.py', result.document)
        self.assertIn('## dir2/sample.py', result.document)

    def test_overlapping_paths_process_each_file_once(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            child = root / 'child'
            child.mkdir()
            source = child / 'sample.py'
            source.write_text('class Sample: pass\n', encoding='utf-8', newline='\n')
            result = ContextGenerator([PythonHandler()]).generate_with_report(
                [str(root), str(child), str(source), str(root)]
            )

        self.assertEqual(result.processed_file_count, 1)
        self.assertEqual(result.total_size_bytes, len('class Sample: pass\n'.encode('utf-8')))
        self.assertEqual(result.document.count('class Sample:'), 1)

    def test_multiple_paths_segment_from_common_base(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            paths = [root / 'dir1', root / 'dir2']
            for directory in paths:
                directory.mkdir()
                (directory / 'sample.py').write_text('class Sample: pass\n', encoding='utf-8')
            result = ContextGenerator([PythonHandler()]).generate_with_report(
                [str(path) for path in paths], segment=1
            )

        self.assertEqual([partition.relative_path for partition in result.partitions], ['dir1.txt', 'dir2.txt'])
        self.assertNotIn('class Sample:', result.document)

    def test_segment_zero_matches_complete_document(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            child = root / 'child'
            child.mkdir()
            (root / 'root.py').write_text('class Root: pass\n', encoding='utf-8')
            (child / 'child.py').write_text('class Child: pass\n', encoding='utf-8')
            generator = ContextGenerator([PythonHandler()])

            result = generator.generate_with_report([str(root)], segment=0)

            self.assertEqual(result.document, generator.generate([str(root)]))
            self.assertEqual(result.partitions, [])
            self.assertNotIn('Directory Index', result.document)

    def test_segment_root_only_keeps_function_details_in_partition(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / 'root.py').write_text(
                'class Root:\n    def method(self, value: int) -> str: pass\n'
                'def helper() -> int: pass\n',
                encoding='utf-8',
            )
            result = ContextGenerator([PythonHandler()]).generate_with_report(
                [str(root)], segment=5, partition_prefix='.tskel',
            )

        self.assertEqual(len(result.partitions), 1)
        partition = result.partitions[0]
        self.assertEqual(partition.relative_path, '_root.txt')
        self.assertEqual(partition.class_names, ['Root'])
        self.assertIn('class Root:', partition.document)
        self.assertIn('method(', partition.document)
        self.assertIn('helper(', partition.document)
        self.assertIn('[_root.txt](.tskel/_root.txt)\n  Root', result.document)
        self.assertNotIn('class Root:', result.document)
        self.assertNotIn('method', result.document)
        self.assertNotIn('helper', result.document)

    def test_segment_function_only_partition_has_link_without_class_names(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / 'functions.py').write_text('def helper(): pass\n', encoding='utf-8')
            result = ContextGenerator([PythonHandler()]).generate_with_report([str(root)], segment=1)

        self.assertEqual(result.partitions[0].class_names, [])
        self.assertTrue(result.document.endswith('- [_root.txt](_root.txt)'))
        self.assertIn('helper(', result.partitions[0].document)
        self.assertNotIn('helper', result.document)

    def test_segment_empty_target_has_no_partition_links(self):
        with TemporaryDirectory() as temp_dir:
            result = ContextGenerator([PythonHandler()]).generate_with_report([temp_dir], segment=1)

        self.assertEqual(result.partitions, [])
        self.assertEqual(result.processed_file_count, 0)
        self.assertIn('Directory Index', result.document)
        self.assertNotIn('_root.txt', result.document)

    def test_generate_does_not_build_a_discarded_report(self):
        report_builder = Mock(spec=ReportBuilder)
        report_builder.build.return_value = ('', 0, [], 0)
        with TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / 'sample.py'
            source_path.write_text('class Sample: pass\n', encoding='utf-8')

            output = ContextGenerator(
                [PythonHandler()],
                report_builder=report_builder,
            ).generate([str(source_path)])

        self.assertIn('class Sample:', output)
        report_builder.build.assert_not_called()

    def test_report_contains_aggregate_metadata_without_file_names(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            first = root / 'first.py'
            second = root / 'second.py'
            first_source = 'class First: pass\n'
            second_source = 'class Second: pass\n'
            first.write_text(first_source, encoding='utf-8')
            second.write_text(second_source, encoding='utf-8')
            expected_size = first.stat().st_size + second.stat().st_size

            result = ContextGenerator([PythonHandler()]).generate_with_report([str(root)])

        self.assertEqual(result.processed_file_count, 2)
        self.assertEqual(result.class_names, ['First', 'Second'])
        self.assertEqual(result.total_size_bytes, expected_size)
        self.assertIn('Source files: 2 files', result.report)
        self.assertEqual(f'Source files: 2 files / {expected_size / 1024:.2f} KB', result.report)
        self.assertNotIn('first.py', result.report)
        self.assertNotIn('second.py', result.report)
        self.assertNotIn('Classes:', result.report)
        self.assertNotIn(str(first), result.report)
        self.assertNotIn(str(second), result.report)


# Request: Keep every format consistent across the two public generation operations.
@pytest.mark.parametrize('output_format', ['text', 'json', 'plantuml', 'mermaid'])
@pytest.mark.parametrize('style', ['auto', 'simple'])
def test_generation_entry_points_preserve_document_and_metadata(tmp_path, capsys, output_format, style):
    source = tmp_path / 'source.py'
    source.write_text('class Repo:\n def save(self): pass\n', encoding='utf-8')
    generator = create_generator(GeneratorConfig(format=output_format, style=style, enable_comment=False))

    document = generator.generate([str(source)])
    result = generator.generate_with_report([str(source)])

    assert document == result.document
    assert 'Repo' in document
    assert result.processed_file_count == 1
    assert result.class_names == ['Repo']
    assert result.total_size_bytes == source.stat().st_size
    assert result.partitions == []
    assert list(tmp_path.iterdir()) == [source]
    assert capsys.readouterr() == ('', '')


@pytest.mark.parametrize('segment', [Segment.FILE, 'file'])
def test_python_file_segmentation_preserves_source_filename(tmp_path: Path, segment):
    source = tmp_path / 'sample.py'
    source.write_text('class Repo: pass\n', encoding='utf-8')

    result = create_generator().generate_with_report([str(source)], segment=segment)

    assert [partition.relative_path for partition in result.partitions] == ['sample.py.txt']


# Request: Preserve validation order and errors consistently across every format.
@pytest.mark.parametrize('output_format', ['text', 'json', 'plantuml', 'mermaid'])
@pytest.mark.parametrize('segment', [True, -1, 6, 1.5, '1'])
def test_invalid_segmentation_is_rejected_before_source_reads(output_format, segment):
    generator = create_generator(GeneratorConfig(format=output_format))
    with pytest.raises(ValueError, match='segment must be an integer from 0 to 5'):
        generator.generate_with_report(['missing-source-directory'], segment=segment)
