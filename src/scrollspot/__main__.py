"""Allow `python -m scrollspot ...`, which also works when the venv path has spaces."""

from scrollspot.cli import app

app(prog_name="scrollspot")
