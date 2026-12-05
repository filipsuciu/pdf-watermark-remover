import pikepdf

from pdf_watermark_remover.cli import main


def _write_pdf(path):
    pdf = pikepdf.Pdf.new()
    page = pdf.add_blank_page()
    page.obj["/Contents"] = pdf.make_stream(
        b"/Artifact << /Subtype /Watermark >> BDC "
        b"0 0 m 10 10 l S EMC"
    )
    pdf.save(path)


def test_files_option_expands_glob_and_writes_all_outputs(tmp_path):
    source_dir = tmp_path / "source"
    output_dir = tmp_path / "output"
    source_dir.mkdir()
    first = source_dir / "first.pdf"
    second = source_dir / "second.pdf"
    _write_pdf(first)
    _write_pdf(second)

    assert main(
        [
            "--files",
            str(source_dir / "*.pdf"),
            "--output-dir",
            str(output_dir),
        ]
    ) == 0

    for source in (first, second):
        destination = output_dir / source.name
        assert destination.is_file()
        with pikepdf.open(destination) as pdf:
            assert len(pikepdf.parse_content_stream(pdf.pages[0])) == 0
        with pikepdf.open(source) as pdf:
            assert len(pikepdf.parse_content_stream(pdf.pages[0])) > 0


def test_folder_option_processes_pdf_files_to_cleaned_subfolder(tmp_path):
    source = tmp_path / "document.PDF"
    _write_pdf(source)
    (tmp_path / "notes.txt").write_text("not a PDF")
    nested = tmp_path / "nested"
    nested.mkdir()
    _write_pdf(nested / "nested.pdf")

    assert main(["--folder", str(tmp_path)]) == 0

    assert (tmp_path / "cleaned" / "document.PDF").is_file()
    assert not (tmp_path / "cleaned" / "nested.pdf").exists()


def test_existing_output_is_preserved_unless_force_is_enabled(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "output.pdf"
    _write_pdf(source)
    output.write_bytes(b"keep this file")

    assert main([str(source), str(output)]) == 1
    assert output.read_bytes() == b"keep this file"

    assert main(["--force", str(source), str(output)]) == 0
    with pikepdf.open(output) as pdf:
        assert len(pikepdf.parse_content_stream(pdf.pages[0])) == 0
