from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pikepdf


def save_pdf(pdf: pikepdf.Pdf, output: Path, replace: bool = False) -> None:
    """Save a PDF atomically without replacing an existing file by default."""
    output = output.expanduser().absolute()
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists() and not replace:
        raise FileExistsError(f"{output} already exists")

    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=f".{output.name}.",
            suffix=".tmp",
            dir=output.parent,
            delete=False,
        ) as temp_file:
            temp_path = Path(temp_file.name)
        pdf.save(temp_path)
        if replace:
            os.replace(temp_path, output)
        else:
            os.link(temp_path, output)
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()
