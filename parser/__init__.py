"""Local, offline document parsing engine (PyMuPDF + MarkItDown)."""
from .pdf_parser import parse_document, ParsedDocument  # noqa: F401
from .extractor import extract_items  # noqa: F401
from .latexify import to_latex  # noqa: F401
