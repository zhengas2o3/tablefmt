# tablefmt

A zero-dependency Python 3.10+ CLI and library for aligned tables.

Install locally with `python3 -m pip install .`, then run:

```sh
tablefmt data.csv --style markdown
cat data.tsv | tablefmt - --sort Age --desc --limit 10
tablefmt data.json --columns Name,Age --max-width 24
# Without installation:
python3 -m tablefmt.cli data.csv
```

Example output:

```text
| Name | Age |
| ---- | --: |
| Ada  |   9 |
| Bob  |  12 |
```

Input defaults to stdin. `--input-format auto|csv|tsv|json` detects JSON
arrays or comma/tab delimiters. CSV and TSV use the first row as headers.
JSON accepts arrays of objects (keys are combined in first-seen order), or
arrays of rows with the first row as headers. Missing/null cells are empty;
extra positional cells and mixed JSON record types are errors.

Styles: `markdown` (default), `ascii`, `unicode`, and borderless `compact`.
Numeric columns align right; disable with `--no-align-numbers`.
`--columns col1,col2` selects and reorders columns. `--sort COL` sorts finite
numbers numerically when possible, otherwise text case-insensitively;
`--desc` reverses order. Empty values sort first ascending. Sorting precedes
column selection, then `--limit N` and `--max-width N` apply.
Widths include headers; long cells end in `...` (widths 1–2 use dots only).
Widths count Python characters, so wide glyphs and combining marks may not
align in terminals. Embedded line breaks/tabs become spaces. Markdown pipes
and backslashes are escaped.

```python
from tablefmt import load_records, transform_records, render_table

headers, rows = load_records('Name,Age\nAda,9\nBob,12\n')
headers, rows = transform_records(headers, rows, sort_by='Age', desc=True)
print(render_table(headers, rows, style='unicode'))
```

Empty input renders no output. Invalid CLI input prints an error to stderr
and exits with status 2. Library validation errors raise `ValueError`.

Run tests: `python3 -m unittest discover -s tests -v`.

Licensed under MIT.
