from __future__ import annotations

import argparse
import glob
import sys
from pathlib import Path
from typing import Sequence

import pikepdf

from . import __version__
from .core import remove_watermarks
from .storage import save_pdf


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Remove Acrobat-style PDF content explicitly tagged "
            "with /Artifact and /Subtype /Watermark."
        )
    )
    parser.add_argument("input", nargs="?", type=Path, help="source PDF")
    parser.add_argument("output", nargs="?", type=Path, help="destination PDF")
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument(
        "--files",
        nargs="+",
        type=Path,
        metavar="PDF",
        help="process multiple PDFs or shell/glob patterns",
    )
    sources.add_argument(
        "--folder",
        type=Path,
        help="process all PDFs in this folder (not recursive)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="destination folder for batch processing",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="report matching watermark sequences without writing a file",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="replace the destination if it already exists",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    return parser


def _collect_files(files: Sequence[Path] | None, folder: Path | None) -> list[Path]:
    if folder is not None:
        source_folder = folder.expanduser()
        if not source_folder.is_dir():
            raise NotADirectoryError(f"{source_folder} is not a directory")
        return sorted(
            path
            for path in source_folder.iterdir()
            if path.is_file() and path.suffix.lower() == ".pdf"
        )

    collected: list[Path] = []
    for item in files or ():
        pattern = str(item.expanduser())
        matches = glob.glob(pattern)
        if matches:
            collected.extend(Path(match) for match in matches)
        elif glob.has_magic(pattern):
            raise FileNotFoundError(f"no files match pattern: {pattern}")
        else:
            collected.append(item.expanduser())

    return sorted(set(collected))


def _process_file(
    source: Path, output: Path | None, dry_run: bool, force: bool
) -> None:
    with pikepdf.open(source) as pdf:
        count = remove_watermarks(pdf)
        if dry_run:
            print(f"{source}: found {count} tagged watermark sequence(s).")
            return

        if output is None:
            raise ValueError("an output path is required when not using --dry-run")
        save_pdf(pdf, output, replace=force)
        print(
            f"{source}: removed {count} tagged watermark sequence(s); "
            f"saved {output}."
        )
        if count == 0:
            print(
                f"{source}: no explicitly tagged watermarks were found; "
                "the output is an unchanged copy."
            )


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)

    try:
        if args.files is not None or args.folder is not None:
            if args.input is not None or args.output is not None:
                parser.error(
                    "positional input/output cannot be combined "
                    "with --files or --folder"
                )
            sources = _collect_files(args.files, args.folder)
            if not sources:
                parser.error("no PDF files found")
            output_dir = args.output_dir
            if args.folder is not None and output_dir is None:
                output_dir = args.folder / "cleaned"
            if args.dry_run:
                outputs = [None] * len(sources)
            else:
                if output_dir is None:
                    parser.error("--output-dir is required when using --files")
                outputs = [output_dir / source.name for source in sources]
        else:
            if args.output_dir is not None:
                parser.error("--output-dir requires --files or --folder")
            if args.input is None:
                parser.error("provide an input PDF, --files, or --folder")
            if not args.dry_run and args.output is None:
                parser.error("output is required unless --dry-run is used")
            sources = [args.input]
            outputs = [args.output]

        resolved_sources = {source.expanduser().resolve() for source in sources}
        resolved_outputs = [
            output.expanduser().resolve() for output in outputs if output is not None
        ]
        if any(output in resolved_sources for output in resolved_outputs):
            parser.error("input and output files must be different")
        if len(set(resolved_outputs)) != len(resolved_outputs):
            parser.error("batch inputs must have unique output filenames")

        failures = 0
        for source, output in zip(sources, outputs):
            try:
                _process_file(source, output, args.dry_run, args.force)
            except (OSError, pikepdf.PdfError) as error:
                print(f"error: {source}: {error}", file=sys.stderr)
                failures += 1
        return 1 if failures else 0
    except (OSError, pikepdf.PdfError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
