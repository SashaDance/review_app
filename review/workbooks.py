from io import BytesIO
from zipfile import BadZipFile, ZipFile

from defusedxml.common import DefusedXmlException
from django.http import FileResponse
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException
from xml.etree.ElementTree import ParseError

from .forms import CARD_FIELDS, QUESTION_FIELDS, ItemForm
from .models import Item, Mode

MAX_ROWS = 1000


def headers(mode):
    return ("topic_code", *(CARD_FIELDS if mode == Mode.CARDS else QUESTION_FIELDS))


def template_response(mode, folder):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Items"
    sheet.append(headers(mode))
    topics = workbook.create_sheet("Topic codes")
    topics.append(["topic_code", "topic", "edition", "page", "source"])
    for topic in folder.topics.filter(active=True).order_by("code"):
        topics.append([topic.code, topic.name, topic.edition, topic.page, topic.source])
    for tab, widths in [(sheet, [22, 42, 42, 28, 28, 28, 19, 40]), (topics, [22, 60, 25, 10, 52])]:
        tab.freeze_panes = "B2"
        for cell, width in zip(tab[1], widths):
            tab.column_dimensions[get_column_letter(cell.column)].width = width
            cell.font = Font(color="FFFFFF", bold=True)
            cell.fill = PatternFill("solid", fgColor="243A33")
        for row in tab.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="center", wrap_text=True)
            tab.row_dimensions[row[0].row].height = 42
        tab.row_dimensions[1].height = 22
    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    return FileResponse(output, as_attachment=True, filename=f"{folder.slug}-{mode}.xlsx")


def read_rows(upload, mode, folder):
    expected = headers(mode)
    try:
        with ZipFile(upload) as archive:
            if sum(entry.file_size for entry in archive.infolist()) > 20 * 1024 * 1024:
                raise ValueError("The workbook is too large when opened.")
        upload.seek(0)
        workbook = load_workbook(upload, read_only=True, keep_links=False)
        try:
            if "Items" not in workbook.sheetnames:
                raise ValueError("Use the template and keep the Items sheet.")
            sheet = workbook["Items"]
            sheet.reset_dimensions()
            rows = sheet.iter_rows(max_col=len(expected) + 1)
            first = next(rows, ())
            actual = tuple(str(cell.value or "").strip() for cell in first)
            if actual != (*expected, ""):
                raise ValueError("Keep the template’s column names and order.")
            return validate_rows(rows, expected, mode, folder)
        finally:
            workbook.close()
    except (BadZipFile, InvalidFileException, ParseError, DefusedXmlException, KeyError, TypeError, IndexError):
        raise ValueError("The workbook couldn’t be read. Download a fresh template and try again.") from None


def validate_rows(rows, expected, mode, folder):
    accepted, errors = [], []
    skipped = 0
    existing = set(Item.objects.filter(
        archived=False, mode=mode, topic__folder=folder
    ).values_list("signature", flat=True))
    for number, row in enumerate(rows, start=2):
        if number > MAX_ROWS + 1:
            raise ValueError(f"Import up to {MAX_ROWS} rows at a time.")
        if all(cell.value is None or not str(cell.value).strip() for cell in row):
            continue
        if row[-1].value is not None or any(cell.data_type in {"f", "e"} for cell in row):
            errors.append((number, "Use only the template columns and enter values without formulas."))
            continue
        values = {key: "" if cell.value is None else str(cell.value).strip() for key, cell in zip(expected, row)}
        form = ItemForm(mode, folder, values)
        if not form.is_valid():
            errors.append((number, " ".join(
                f"{form.fields[key].label}: {error}" if key in form.fields else str(error)
                for key, messages in form.errors.items() for error in messages
            )))
            continue
        topic = form.cleaned_data["topic_code"].pk
        content = form.content()
        signature = Item.make_signature(mode, topic, content)
        if signature in existing:
            skipped += 1
            continue
        existing.add(signature)
        accepted.append({"topic_id": topic, "content": content, "signature": signature})
    return accepted, errors, skipped
