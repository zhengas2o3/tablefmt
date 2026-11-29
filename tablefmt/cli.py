"""Command-line interface for tablefmt."""
import argparse
import sys

from .core import load_records, render_table, transform_records


def main(argv=None):
    parser = argparse.ArgumentParser(description="Format CSV, TSV or JSON as an aligned table.")
    parser.add_argument("input", nargs="?", default="-", help="UTF-8 input file, or - for stdin (default)")
    parser.add_argument("--input-format", choices=["auto", "csv", "tsv", "json"], default="auto")
    parser.add_argument("--style", choices=["markdown", "ascii", "unicode", "compact"], default="markdown")
    parser.add_argument("--columns", help="comma-separated column names")
    parser.add_argument("--sort", metavar="COL")
    parser.add_argument("--desc", action="store_true")
    parser.add_argument("--limit", type=int, metavar="N")
    parser.add_argument("--max-width", type=int, metavar="N")
    parser.add_argument("--no-align-numbers", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.input == "-":
            text = sys.stdin.read()
        else:
            with open(args.input, encoding="utf-8-sig", newline="") as source:
                text = source.read()
        headers, rows = load_records(text, args.input_format)
        headers, rows = transform_records(headers, rows, args.columns, args.sort, args.desc, args.limit, args.max_width)
        output = render_table(headers, rows, args.style, not args.no_align_numbers)
        if output:
            print(output)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
