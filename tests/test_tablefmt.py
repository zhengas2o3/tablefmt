import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tablefmt import load_records, render_table, transform_records


class LoadTests(unittest.TestCase):
    def test_csv_auto(self):
        self.assertEqual(load_records('name,age\n"Doe, Jane",20\n'), (["name", "age"], [["Doe, Jane", "20"]]))

    def test_tsv_auto(self):
        self.assertEqual(load_records('name\tage\nJane\t20'), (["name", "age"], [["Jane", "20"]]))

    def test_json_objects(self):
        self.assertEqual(load_records(' [{"a":1},{"b":2,"a":null}]'), (["a", "b"], [["1", ""], ["", "2"]]))

    def test_json_rows(self):
        self.assertEqual(load_records('[["a","b"],[1],[2,3]]'), (["a", "b"], [["1", ""], ["2", "3"]]))

    def test_explicit_formats(self):
        self.assertEqual(load_records('a\tb\nx\ty', 'tsv')[1], [["x", "y"]])
        self.assertEqual(load_records('a\tb\nx\ty', 'csv')[0], ["a b"])
        self.assertEqual(load_records('[{"a":true}]', 'json')[1], [["True"]])

    def test_empty(self):
        for text in ('', ' \n', '[]', '\ufeff'):
            self.assertEqual(load_records(text), ([], []))
        self.assertEqual(load_records('a,b\n'), (["a", "b"], []))

    def test_bom_blank_and_missing(self):
        self.assertEqual(load_records('\ufeffa,b\n\nx\n'), (["a", "b"], [["x", ""]]))

    def test_invalid(self):
        for text, fmt in [('{}', 'json'), ('[1,2]', 'json'), ('[{},[]]', 'json'), ('[', 'auto'), ('a\nx,y', 'csv'), ('a\n"x', 'csv'), ('a', 'xml')]:
            with self.subTest(text=text, fmt=fmt), self.assertRaises(ValueError):
                load_records(text, fmt)


class TransformTests(unittest.TestCase):
    def setUp(self):
        self.headers = ['name', 'score']
        self.rows = [['Zoe', '2'], ['amy', '10'], ['Bob', '-1']]

    def test_numeric_sort(self):
        self.assertEqual(transform_records(self.headers, self.rows, sort_by='score')[1], [self.rows[2], self.rows[0], self.rows[1]])
        self.assertEqual(transform_records(self.headers, self.rows, sort_by='score', desc=True)[1][0], self.rows[1])

    def test_lexical_sort(self):
        self.assertEqual(transform_records(self.headers, self.rows, sort_by='name')[1][0], self.rows[1])

    def test_subset_sort_limit_and_no_mutation(self):
        self.assertEqual(transform_records(self.headers, self.rows, columns=['name'], sort_by='score', limit=1), (['name'], [['Bob']]))
        self.assertEqual(self.rows[0], ['Zoe', '2'])
        self.assertEqual(transform_records(self.headers, self.rows, columns='score,name')[0], ['score', 'name'])
        self.assertEqual(transform_records(self.headers, self.rows, limit=0)[1], [])

    def test_truncation(self):
        self.assertEqual(transform_records(['heading'], [['abcdef'], ['abc']], max_width=5), (['he...'], [['ab...'], ['abc']]))
        self.assertEqual(transform_records(['long'], [['abc']], max_width=2), (['..'], [['..']]))

    def test_empty_sort_cells(self):
        self.assertEqual(transform_records(['x'], [['2'], [''], ['1']], sort_by='x')[1], [[''], ['1'], ['2']])

    def test_invalid_options(self):
        for kwargs in ({'columns': ['missing']}, {'sort_by': 'missing'}, {'limit': -1}, {'max_width': 0}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                transform_records(self.headers, self.rows, **kwargs)


class RenderTests(unittest.TestCase):
    def test_markdown_exact(self):
        self.assertEqual(render_table(['Name', 'Age'], [['Ada', '9'], ['Bob', '12']]), '| Name | Age |\n| ---- | --: |\n| Ada  |   9 |\n| Bob  |  12 |')

    def test_ascii_exact(self):
        self.assertEqual(render_table(['x'], [['1']], 'ascii'), '+---+\n| x |\n+---+\n| 1 |\n+---+')

    def test_unicode_exact(self):
        self.assertEqual(render_table(['x'], [['1']], 'unicode'), '┌───┐\n│ x │\n├───┤\n│ 1 │\n└───┘')

    def test_compact_exact(self):
        self.assertEqual(render_table(['Name', 'Age'], [['Ada', '9'], ['Bob', '12']], 'compact'), 'Name  Age\nAda     9\nBob    12')

    def test_numeric_and_disabled(self):
        rows = [['-1.5'], ['2e3'], ['']]
        self.assertIn('|  2e3 |', render_table(['n'], rows))
        self.assertIn('| 2e3  |', render_table(['n'], rows, align_numbers=False))
        self.assertNotIn(':', render_table(['n'], [['NaN'], ['2']]))
        self.assertNotIn(':', render_table(['n'], [['x'], ['2']]))

    def test_markdown_escape_and_multiline(self):
        result = render_table(['a|b'], [['x\\y\nnext']])
        self.assertIn('a\\|b', result)
        self.assertIn('x\\\\y next', result)

    def test_empty_and_header_only(self):
        for style in ('markdown', 'ascii', 'unicode', 'compact'):
            self.assertEqual(render_table([], [], style), '')
            self.assertIn('name', render_table(['name'], [], style))
        with self.assertRaises(ValueError):
            render_table([], [], 'unknown')


class CliTests(unittest.TestCase):
    def run_cli(self, *args, text=''):
        return subprocess.run([sys.executable, '-m', 'tablefmt.cli', *args], input=text, capture_output=True, text=True)

    def test_stdin(self):
        result = self.run_cli('-', '--style', 'unicode', text='a,b\nx,2')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('┌', result.stdout)
        self.assertIn('x', result.stdout)

    def test_file_and_options(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'data.csv'
            path.write_text('name,score\nAlexandra,2\nBob,10\n', encoding='utf-8')
            result = self.run_cli(str(path), '--input-format', 'csv', '--sort', 'score', '--desc', '--limit', '1', '--columns', 'name', '--max-width', '4', '--style', 'compact', '--no-align-numbers')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, 'name\nBob\n')

    def test_empty_and_error(self):
        self.assertEqual(self.run_cli().stdout, '')
        for args, text in [(('--limit', '-1'), 'a\nx'), (('--sort', 'missing'), 'a\nx'), (('--input-format', 'json'), '{}'), (('/nonexistent/tablefmt.csv',), '')]:
            result = self.run_cli(*args, text=text)
            self.assertEqual(result.returncode, 2)
            self.assertIn('error:', result.stderr)


if __name__ == '__main__':
    unittest.main()
