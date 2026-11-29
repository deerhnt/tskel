import unittest

from tskel.output.outline_formatter import OutlineFormatter
from tskel.renderers.text_output_renderer import TextOutputRenderer
from tskel.relation.relation_resolver import RelationResolver
from tskel.relation.relation_models import RelationConfigure


class TestPartitionIndex(unittest.TestCase):
    def test_separates_file_entries_with_one_blank_line(self):
        index = TextOutputRenderer(OutlineFormatter(), RelationResolver(), RelationConfigure()).format_partition_index([
            ('_root.txt', ['Root']),
            ('alpha.txt', []),
            ('nested/beta.txt', ['Beta']),
        ], path_prefix='.tskel')

        self.assertIn('  Root\n\n- [alpha.txt]', index)
        self.assertIn('[alpha.txt](.tskel/alpha.txt)\n\n.tskel/nested/', index)
        self.assertNotIn('\n\n\n', index)

    def test_wraps_class_names_at_five_names_with_continuation_commas(self):
        first = '  Class0, Class1, Class2, Class3, Class4'
        second = '  Class5, Class6, Class7, Class8, Class9'
        cases = (
            (0, []),
            (1, ['  Class0']),
            (4, ['  Class0, Class1, Class2, Class3']),
            (5, [first]),
            (6, [first + ',', '  Class5']),
            (10, [first + ',', second]),
            (11, [first + ',', second + ',', '  Class10']),
        )
        for count, expected in cases:
            with self.subTest(count=count):
                names = [f'Class{number}' for number in range(count)]
                index = TextOutputRenderer(OutlineFormatter(), RelationResolver(), RelationConfigure()).format_partition_index([('_root.txt', names)])
                name_lines = [line for line in index.splitlines() if line.startswith('  ')]

                self.assertEqual(name_lines, expected)
                self.assertEqual(
                    [name for line in name_lines for name in line.strip().rstrip(',').split(', ')], names,
                )
