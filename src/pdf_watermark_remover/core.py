from __future__ import annotations

from typing import Any

import pikepdf


def _is_watermark_instruction(
    instruction: Any, resources: pikepdf.Object | None
) -> bool:
    if str(instruction.operator) != "BDC" or len(instruction.operands) < 2:
        return False

    tag, properties = instruction.operands[:2]
    if str(tag) != "/Artifact":
        return False

    if isinstance(properties, pikepdf.Name):
        property_resources = resources.get("/Properties") if resources else None
        properties = (
            property_resources.get(properties) if property_resources else None
        )

    return (
        isinstance(properties, pikepdf.Dictionary)
        and str(properties.get("/Subtype", "")) == "/Watermark"
    )


def _remove_marked_watermarks(
    instructions: list[Any], resources: pikepdf.Object | None
) -> tuple[list[Any], int]:
    result: list[Any] = []
    stack: list[bool] = []
    hidden_depth = 0
    removed = 0

    for instruction in instructions:
        operator = str(instruction.operator)
        hidden = hidden_depth > 0

        if operator == "BDC":
            is_watermark = not hidden and _is_watermark_instruction(
                instruction, resources
            )
            stack.append(is_watermark)
            if is_watermark:
                hidden_depth += 1
                removed += 1
            elif not hidden:
                result.append(instruction)
        elif operator == "BMC":
            stack.append(False)
            if not hidden:
                result.append(instruction)
        elif operator == "EMC":
            if stack:
                was_watermark = stack.pop()
                if was_watermark:
                    hidden_depth -= 1
                if not hidden:
                    result.append(instruction)
            elif not hidden:
                result.append(instruction)
        elif not hidden:
            result.append(instruction)

    return result, removed


def remove_watermarks(pdf: pikepdf.Pdf) -> int:
    """Remove marked-content sequences whose artifact subtype is Watermark."""
    removed = 0
    visited_forms: set[tuple[int, int]] = set()

    def process_resources(resources: pikepdf.Object | None) -> None:
        nonlocal removed
        if not resources:
            return

        xobjects = resources.get("/XObject")
        if not xobjects:
            return

        for xobject in xobjects.values():
            if not isinstance(xobject, pikepdf.Stream):
                continue
            if str(xobject.get("/Subtype", "")) != "/Form":
                continue

            objgen = tuple(xobject.objgen)
            if objgen in visited_forms:
                continue
            visited_forms.add(objgen)

            form_resources = xobject.get("/Resources") or resources
            instructions = pikepdf.parse_content_stream(xobject)
            rewritten, count = _remove_marked_watermarks(
                instructions, form_resources
            )
            if count:
                xobject.write(pikepdf.unparse_content_stream(rewritten))
                removed += count
            process_resources(form_resources)

    for page in pdf.pages:
        resources = page.get("/Resources")
        instructions = pikepdf.parse_content_stream(page)
        rewritten, count = _remove_marked_watermarks(instructions, resources)
        if count:
            page.obj["/Contents"] = pdf.make_stream(
                pikepdf.unparse_content_stream(rewritten)
            )
            removed += count
        process_resources(resources)

    return removed
