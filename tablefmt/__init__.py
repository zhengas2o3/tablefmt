"""Read, transform, and render tabular data without runtime dependencies."""
from .core import load_records, render_table, transform_records

__all__ = ["load_records", "transform_records", "render_table"]
__version__ = "1.0.0"
