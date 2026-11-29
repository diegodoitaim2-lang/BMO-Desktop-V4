#!/usr/bin/env python3
"""Validate the backend source using the repository's own path."""

import ast
from pathlib import Path


path = Path(__file__).resolve().parents[1] / "backend" / "bmo_backend.py"
source = path.read_text(encoding="utf-8")

try:
    ast.parse(source, filename=str(path))
except SyntaxError as error:
    print(f"ast.parse error at line {error.lineno}: {error.msg}")
    raise SystemExit(1)

print(f"OK - ast.parse: {path}")
