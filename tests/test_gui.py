from pathlib import Path

import pytest

from pdf_watermark_remover.gui import collect_pdf_files, output_filename


def test_collect_pdf_files_accepts_files_and_folder_selections(tmp_path):
    folder = tmp_path / "folder"
    nested = folder / "nested"
    nested.mkdir(parents=True)
    top_level_pdf = folder / "top.PDF"
    nested_pdf = nested / "nested.pdf"
    text_file = folder / "notes.txt"
    top_level_pdf.touch()
    nested_pdf.touch()
    text_file.touch()

    assert collect_pdf_files([top_level_pdf, folder]) == [top_level_pdf]
    assert set(collect_pdf_files([folder], recursive=True)) == {
        top_level_pdf,
        nested_pdf,
    }


def test_output_filename_applies_rename_modes_and_preserves_extension():
    source = Path("report.PDF")

    assert output_filename(source, "Append suffix", "_cleaned", 1) == (
        "report_cleaned.PDF"
    )
    assert output_filename(source, "Prepend prefix", "fixed_", 1) == (
        "fixed_report.PDF"
    )
    assert output_filename(
        source, "Custom name template", "{index}-{name}", 3
    ) == "3-report.PDF"
    assert output_filename(source, "Keep original name", "", 1) == "report.PDF"


def test_output_filename_rejects_path_components():
    with pytest.raises(ValueError, match="Invalid output name"):
        output_filename(Path("report.pdf"), "Append suffix", "/tmp", 1)
