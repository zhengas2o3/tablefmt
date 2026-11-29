"""Small, dependency-free tabular data utilities.

Records are represented as a list of header strings and a list of string rows.
CSV/TSV use their first row as headers. JSON accepts objects or arrays; arrays
use their first row as headers. Missing cells become empty strings.
"""
import csv
import io
import json
from decimal import Decimal, InvalidOperation


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False)
    return str(value).replace("\r\n", " ").replace("\n", " ").replace("\r", " ").replace("\t", " ")


def _normalize(headers, rows):
    headers = [_cell(h) for h in headers]
    result = []
    for row in rows:
        row = list(row)
        if len(row) > len(headers):
            raise ValueError("row has more cells than headers")
        result.append([_cell(v) for v in row] + [""] * (len(headers) - len(row)))
    return headers, result


def load_records(text, fmt="auto"):
    """Load CSV, TSV, or a JSON array, returning ``(headers, rows)``.

    JSON object keys form a union in first-seen order. Empty input returns two
    empty lists. Malformed input and unsupported formats raise ValueError.
    """
    if fmt not in {"auto", "csv", "tsv", "json"}:
        raise ValueError(f"unknown input format: {fmt}")
    text = text.lstrip("\ufeff")
    if not text.strip():
        return [], []
    if fmt == "auto":
        if text.lstrip().startswith("["):
            fmt = "json"
        else:
            # Count delimiters outside quoted cells, including multiline headers.
            counts = []
            for delimiter in (",", "\t"):
                first = next(csv.reader(io.StringIO(text), delimiter=delimiter), [])
                counts.append(len(first))
            fmt = "tsv" if counts[1] > counts[0] else "csv"
    if fmt == "json":
        data = json.loads(text)
        if not isinstance(data, list):
            raise ValueError("JSON input must be an array")
        if not data:
            return [], []
        if all(isinstance(record, dict) for record in data):
            headers = list(dict.fromkeys(key for record in data for key in record))
            return _normalize(headers, [[record.get(h) for h in headers] for record in data])
        if all(isinstance(record, list) for record in data):
            return _normalize(data[0], data[1:])
        raise ValueError("JSON array must contain only objects or only arrays")
    try:
        records = list(csv.reader(io.StringIO(text), delimiter="\t" if fmt == "tsv" else ",", strict=True))
    except csv.Error as exc:
        raise ValueError(f"invalid delimited input: {exc}") from exc
    records = [row for row in records if row]
    return _normalize(records[0], records[1:]) if records else ([], [])


def _number(value):
    try:
        number = Decimal(value.strip())
        return number if number.is_finite() else None
    except (InvalidOperation, ValueError):
        return None


def transform_records(headers, rows, columns=None, sort_by=None, desc=False,
                      limit=None, max_width=None):
    """Copy, sort, select columns, limit rows, then truncate cells.

    Sort uses numeric order when every nonempty value is numeric, otherwise
    case-insensitive lexical order. Sorting can reference an unselected column.
    Widths below three use dots only; width applies to headers as well as cells.
    """
    headers, rows = _normalize(headers, rows)
    if limit is not None and limit < 0:
        raise ValueError("limit must be nonnegative")
    if max_width is not None and max_width < 1:
        raise ValueError("max_width must be positive")
    if sort_by is not None:
        if sort_by not in headers:
            raise ValueError(f"unknown sort column: {sort_by}")
        index = headers.index(sort_by)
        numeric = all(_number(row[index]) is not None for row in rows if row[index].strip())
        def key(row):
            value = row[index]
            return (bool(value.strip()), _number(value) if numeric and value.strip() else value.casefold())
        rows.sort(key=key, reverse=desc)
    if columns is not None:
        if isinstance(columns, str):
            columns = [part.strip() for part in columns.split(",")]
        columns = list(columns)
        for column in columns:
            if column not in headers:
                raise ValueError(f"unknown column: {column}")
        indices = [headers.index(column) for column in columns]
        headers = [headers[i] for i in indices]
        rows = [[row[i] for i in indices] for row in rows]
    if limit is not None:
        rows = rows[:limit]
    if max_width is not None:
        def truncate(value):
            return value if len(value) <= max_width else value[:max(0, max_width - 3)] + "." * min(3, max_width)
        headers = [truncate(h) for h in headers]
        rows = [[truncate(v) for v in row] for row in rows]
    return headers, rows


def render_table(headers, rows, style="markdown", align_numbers=True):
    """Render a table without a trailing newline; empty headers render as ''.

    Numeric columns contain at least one nonempty cell and exclusively finite
    numbers. Width is measured in Python characters, not terminal display cells.
    """
    if style not in {"markdown", "ascii", "unicode", "compact"}:
        raise ValueError(f"unknown table style: {style}")
    headers, rows = _normalize(headers, rows)
    if not headers:
        return ""
    numeric = []
    for i in range(len(headers)):
        values = [row[i] for row in rows if row[i].strip()]
        numeric.append(bool(align_numbers and values and all(_number(v) is not None for v in values)))
    if style == "markdown":
        def escape(value):
            return value.replace("\\", "\\\\").replace("|", "\\|")
        headers = [escape(h) for h in headers]
        rows = [[escape(v) for v in row] for row in rows]
    widths = [max([len(headers[i]), 3 if style == "markdown" else 1] + [len(row[i]) for row in rows]) for i in range(len(headers))]
    def cells(row):
        return [value.rjust(w) if right else value.ljust(w) for value, w, right in zip(row, widths, numeric)]
    if style == "compact":
        return "\n".join("  ".join(cells(row)).rstrip() for row in [headers] + rows)
    if style == "markdown":
        line = lambda row: "| " + " | ".join(cells(row)) + " |"
        separator = "| " + " | ".join("-" * (w - 1) + ":" if right else "-" * w for w, right in zip(widths, numeric)) + " |"
        return "\n".join([line(headers), separator] + [line(row) for row in rows])
    if style == "ascii":
        top = middle = bottom = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
        vertical = "|"
    else:
        def border(left, join, right):
            return left + join.join("─" * (w + 2) for w in widths) + right
        top, middle, bottom = border("┌", "┬", "┐"), border("├", "┼", "┤"), border("└", "┴", "┘")
        vertical = "│"
    def line(row):
        return vertical + " " + (" " + vertical + " ").join(cells(row)) + " " + vertical
    return "\n".join([top, line(headers), middle] + [line(row) for row in rows] + [bottom])
