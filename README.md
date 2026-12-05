# PDF Watermark Remover

PDF Watermark Remover is a local desktop and command-line application for
removing Acrobat-style watermark content that is explicitly tagged in a PDF as
`/Artifact` with `/Subtype /Watermark`. Your documents stay on your computer;
the application does not upload them.

> **Important:** This tool only detects explicitly tagged watermarks. Untagged
> or differently encoded watermarks may remain. Review the output before using
> it, and only modify documents you own or are authorized to change.

## Download

Prebuilt Linux x86_64 downloads are available on the
[Releases page](https://github.com/filipsuciu/pdf-watermark-remover/releases):

| Download | Description |
| --- | --- |
| `PDFWatermarkRemover-x86_64.AppImage` | Desktop application in a single AppImage |
| `PDFWatermarkRemover-linux-x86_64.tar.gz` | Unpacked desktop application bundle |
| `pdf-watermark-remover-cli-linux-x86_64.tar.gz` | CLI executable and license |
| `SHA256SUMS` | SHA-256 checksums for the release downloads |

### Run the desktop app

For the AppImage, make it executable and launch it:

```sh
chmod +x PDFWatermarkRemover-x86_64.AppImage
./PDFWatermarkRemover-x86_64.AppImage
```

If your Linux system does not support AppImages, download and extract
`PDFWatermarkRemover-linux-x86_64.tar.gz`, then run
`PDFWatermarkRemover/PDFWatermarkRemover` from the extracted directory.

### Run the standalone CLI

```sh
tar -xzf pdf-watermark-remover-cli-linux-x86_64.tar.gz
./pdf-watermark-remover-linux-x86_64 --help
```

The prebuilt downloads target Linux x86_64. Other systems can install the Python
package below.

## Desktop features

- Add PDFs with the file picker or drag and drop files and folders.
- Optionally scan selected folders recursively.
- Save beside each source PDF or choose a destination folder.
- Append a suffix, prepend a prefix, use a `{name}` / `{index}` template, or
  retain the original filename.
- Avoid replacing existing files by default, or explicitly enable replacement.
- Process files in the background while keeping the interface responsive.

## Install from source

Requires Python 3.10 or later and Tk support for the desktop application.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install .
```

Start the desktop app with:

```sh
pdf-watermark-remover-gui
```

## Command-line usage

```sh
# Process one PDF (the source is not overwritten)
pdf-watermark-remover input.pdf cleaned.pdf

# Report matches without writing a file
pdf-watermark-remover --dry-run input.pdf

# Replace the destination if it already exists
pdf-watermark-remover --force input.pdf cleaned.pdf

# Process multiple PDFs into a destination directory
pdf-watermark-remover --files ./*.pdf --output-dir ./cleaned

# Process PDFs directly inside a folder; defaults to a cleaned/ subfolder
pdf-watermark-remover --folder ./pdfs
```

`--files` accepts multiple paths and glob patterns. Unquoted shell wildcards
such as `./*.pdf` work, and quoted patterns are expanded by the application.
`--output-dir` is required with `--files` unless using `--dry-run`.
`--folder` processes PDFs directly inside that folder, not its subfolders.
Existing output files are preserved unless `--force` is provided.

## Build and test

Run the test suite:

```sh
python -m pip install pytest
python -m pytest
```

On Linux x86_64, build the AppImage with:

```sh
python -m pip install -e ".[appimage]"
./scripts/build_appimage.sh
```

The script writes `dist/PDFWatermarkRemover-x86_64.AppImage`. Set `PYTHON` to
choose the Python interpreter or `APPIMAGETOOL` to use an existing
`appimagetool` executable. Pushing a version tag such as `v0.1.0` runs the
GitHub Actions release workflow, which builds the AppImage, desktop bundle,
standalone CLI executable, and checksums, then attaches them to a GitHub
Release.

## License

This project is distributed under the Apache License 2.0. See [LICENSE](LICENSE).
