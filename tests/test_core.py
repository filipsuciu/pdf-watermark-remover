import pikepdf

from pdf_watermark_remover.core import remove_watermarks


def _pdf_with_content(content: bytes) -> pikepdf.Pdf:
    pdf = pikepdf.Pdf.new()
    page = pdf.add_blank_page()
    page.obj["/Contents"] = pdf.make_stream(content)
    return pdf


def test_removes_only_artifact_watermark_sequence():
    pdf = _pdf_with_content(
        b"0 0 m 10 10 l S "
        b"/Artifact << /Subtype /Watermark >> BDC "
        b"BT /F1 12 Tf (watermark) Tj ET EMC "
        b"1 1 m 20 20 l S"
    )

    assert remove_watermarks(pdf) == 1
    content = pikepdf.parse_content_stream(pdf.pages[0])
    operators = [str(instruction.operator) for instruction in content]
    assert operators == ["m", "l", "S", "m", "l", "S"]


def test_preserves_other_artifacts_and_unmarked_content():
    pdf = _pdf_with_content(
        b"/Artifact << /Subtype /Layout >> BDC "
        b"0 0 m 10 10 l S EMC"
    )

    assert remove_watermarks(pdf) == 0
    operators = [
        str(instruction.operator)
        for instruction in pikepdf.parse_content_stream(pdf.pages[0])
    ]
    assert operators == ["BDC", "m", "l", "S", "EMC"]


def test_resolves_watermark_property_name():
    pdf = _pdf_with_content(
        b"/Artifact /WM BDC 0 0 m 10 10 l S EMC"
    )
    page = pdf.pages[0]
    page.obj["/Resources"] = pikepdf.Dictionary(
        Properties=pikepdf.Dictionary(
            WM=pikepdf.Dictionary(Subtype=pikepdf.Name("/Watermark"))
        )
    )

    assert remove_watermarks(pdf) == 1
    assert len(pikepdf.parse_content_stream(page)) == 0


def test_removes_watermark_inside_form_xobject():
    pdf = _pdf_with_content(b"/Fm0 Do")
    form = pdf.make_stream(
        b"/Artifact << /Subtype /Watermark >> BDC "
        b"0 0 m 10 10 l S EMC"
    )
    form["/Type"] = pikepdf.Name("/XObject")
    form["/Subtype"] = pikepdf.Name("/Form")
    form["/BBox"] = pikepdf.Array([0, 0, 100, 100])
    form["/Resources"] = pikepdf.Dictionary()
    pdf.pages[0].obj["/Resources"] = pikepdf.Dictionary(
        XObject=pikepdf.Dictionary(Fm0=form)
    )

    assert remove_watermarks(pdf) == 1
    assert len(pikepdf.parse_content_stream(form)) == 0
