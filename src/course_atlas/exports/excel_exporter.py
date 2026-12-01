"""Excel (.xlsx) exporter for CourseAtlas catalogs."""

from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell.cell import Cell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from course_atlas.catalog.models import Catalog, CatalogRecord

HEADER_FILL = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
HEADER_FONT = Font(bold=True, color="FFFFFF")
SECTION_FILL = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
SECTION_FONT = Font(bold=True, color="1F4E78")
HYPERLINK_FONT = Font(color="0563C1", underline="single")
DEFAULT_ALIGN = Alignment(vertical="top")

CATALOG_HEADERS = [
    "Course Title",
    "Original Folder Name",
    "Main Category",
    "Subcategory",
    "Tags",
    "Title Language",
    "Teaching Language",
    "Confidence",
    "Review Required",
    "Original URL",
    "Visible Size",
    "Modified Date",
]

NEEDS_REVIEW_HEADERS = [
    "Original Folder Name",
    "Course Title",
    "Main Category",
    "Subcategory",
    "Confidence",
    "Preliminary Status",
    "Review Reason",
    "Reasoning",
    "Original URL",
    "Visible Size",
    "Modified Date",
]

OTHER_FOLDERS_HEADERS = [
    "Original Folder Name",
    "Preliminary Status",
    "Main Category",
    "Original URL",
    "Visible Size",
    "Modified Date",
]


def _set_text(cell: Cell, value: str | None) -> None:
    """Assign text safely while keeping original characters completely intact."""
    text = value or ""
    cell.value = text
    cell.alignment = DEFAULT_ALIGN
    # Prevent folder names starting with '=' from being evaluated as Excel formulas.
    if text.startswith("="):
        cell.data_type = "s"


def _set_hyperlink(cell: Cell, url: str) -> None:
    """Write an exact source URL as a clickable Excel hyperlink."""
    cell.value = url
    cell.alignment = DEFAULT_ALIGN
    if url:
        cell.hyperlink = url
        cell.font = HYPERLINK_FONT


def _set_confidence(cell: Cell, confidence: float | None) -> None:
    """Write confidence score numerically when available, or blank otherwise."""
    cell.alignment = DEFAULT_ALIGN
    if confidence is None:
        cell.value = ""
    else:
        cell.value = round(confidence, 4)
        cell.number_format = "0.00"


def _apply_header_row(ws: Worksheet, headers: list[str]) -> None:
    """Write and style the header row, freeze top row, and enable auto-filter."""
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 24
    ws.freeze_panes = "A2"


def _finalize_table_sheet(ws: Worksheet, column_count: int) -> None:
    """Enable column filters and set readable column widths."""
    last_col_letter = get_column_letter(column_count)
    ws.auto_filter.ref = f"A1:{last_col_letter}{max(1, ws.max_row)}"
    _auto_size_columns(ws, min_width=14, max_width=50)


def _auto_size_columns(ws: Worksheet, min_width: int = 14, max_width: int = 50) -> None:
    """Adjust column widths based on visible content with sensible bounds."""
    for col_cells in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col_cells[0].column or 1)
        for cell in col_cells:
            val_str = str(cell.value or "")
            # Measure only the longest line if multi-line text appears
            longest_line = max((len(line) for line in val_str.splitlines()), default=0)
            if longest_line > max_len:
                max_len = longest_line
        ws.column_dimensions[col_letter].width = max(min_width, min(max_len + 4, max_width))


def _write_catalog_sheet(ws: Worksheet, records: list[CatalogRecord]) -> None:
    """Populate Sheet 1: Catalog."""
    _apply_header_row(ws, CATALOG_HEADERS)
    for row_idx, rec in enumerate(records, start=2):
        _set_text(ws.cell(row=row_idx, column=1), rec.course_title)
        _set_text(ws.cell(row=row_idx, column=2), rec.original_name)
        _set_text(ws.cell(row=row_idx, column=3), rec.main_category)
        _set_text(ws.cell(row=row_idx, column=4), rec.subcategory)
        _set_text(ws.cell(row=row_idx, column=5), ", ".join(rec.tags))
        _set_text(ws.cell(row=row_idx, column=6), rec.title_language)
        _set_text(ws.cell(row=row_idx, column=7), rec.teaching_language)
        _set_confidence(ws.cell(row=row_idx, column=8), rec.confidence)
        _set_text(ws.cell(row=row_idx, column=9), "Yes" if rec.needs_review else "No")
        _set_hyperlink(ws.cell(row=row_idx, column=10), rec.source_url)
        _set_text(ws.cell(row=row_idx, column=11), rec.visible_size)
        _set_text(ws.cell(row=row_idx, column=12), rec.modified_date)

    _finalize_table_sheet(ws, len(CATALOG_HEADERS))


def _write_needs_review_sheet(ws: Worksheet, records: list[CatalogRecord]) -> None:
    """Populate Sheet 2: Needs Review."""
    _apply_header_row(ws, NEEDS_REVIEW_HEADERS)
    for row_idx, rec in enumerate(records, start=2):
        _set_text(ws.cell(row=row_idx, column=1), rec.original_name)
        _set_text(ws.cell(row=row_idx, column=2), rec.course_title)
        _set_text(ws.cell(row=row_idx, column=3), rec.main_category)
        _set_text(ws.cell(row=row_idx, column=4), rec.subcategory)
        _set_confidence(ws.cell(row=row_idx, column=5), rec.confidence)
        _set_text(ws.cell(row=row_idx, column=6), rec.preliminary_status)
        _set_text(ws.cell(row=row_idx, column=7), rec.review_reason or "Needs manual review")
        _set_text(ws.cell(row=row_idx, column=8), rec.reasoning)
        _set_hyperlink(ws.cell(row=row_idx, column=9), rec.source_url)
        _set_text(ws.cell(row=row_idx, column=10), rec.visible_size)
        _set_text(ws.cell(row=row_idx, column=11), rec.modified_date)

    _finalize_table_sheet(ws, len(NEEDS_REVIEW_HEADERS))


def _write_other_folders_sheet(ws: Worksheet, records: list[CatalogRecord]) -> None:
    """Populate Sheet 3: Other Folders."""
    _apply_header_row(ws, OTHER_FOLDERS_HEADERS)
    for row_idx, rec in enumerate(records, start=2):
        _set_text(ws.cell(row=row_idx, column=1), rec.original_name)
        _set_text(ws.cell(row=row_idx, column=2), rec.preliminary_status)
        main_cat = "" if rec.main_category == "Unknown" else rec.main_category
        _set_text(ws.cell(row=row_idx, column=3), main_cat)
        _set_hyperlink(ws.cell(row=row_idx, column=4), rec.source_url)
        _set_text(ws.cell(row=row_idx, column=5), rec.visible_size)
        _set_text(ws.cell(row=row_idx, column=6), rec.modified_date)

    _finalize_table_sheet(ws, len(OTHER_FOLDERS_HEADERS))


def _format_stat_value(value: int | str | None) -> int | str:
    """Return numeric/string statistic or 'Unavailable' when not provided by prior phases."""
    if value is None:
        return "Unavailable"
    return value


def _write_summary_sheet(ws: Worksheet, catalog: Catalog) -> None:
    """Populate Sheet 4: Summary with statistics and category distribution."""
    stats = catalog.statistics

    _apply_header_row(ws, ["Metric", "Value"])
    ws.freeze_panes = None  # Summary is a key-value report rather than a scrollable table

    summary_rows: list[tuple[str, int | str]] = [
        ("Source Website", _format_stat_value(stats.source_website)),
        ("Total Entries Scanned", _format_stat_value(stats.total_entries_scanned)),
        ("Total Folders", _format_stat_value(stats.total_folders)),
        ("Total Files", _format_stat_value(stats.total_files)),
        ("Total Course Candidates", stats.total_course_candidates),
        ("Successfully Classified Courses", stats.successfully_classified_courses),
        ("Records Needing Review", stats.records_needing_review),
        ("Organizational Folders", stats.organizational_folders),
        ("Classification Failures", _format_stat_value(stats.classification_failures)),
    ]

    for row_idx, (label, val) in enumerate(summary_rows, start=2):
        _set_text(ws.cell(row=row_idx, column=1), label)
        val_cell = ws.cell(row=row_idx, column=2)
        if isinstance(val, int):
            val_cell.value = val
            val_cell.alignment = DEFAULT_ALIGN
        else:
            _set_text(val_cell, val)

    section_row = len(summary_rows) + 3
    cat_header = ws.cell(row=section_row, column=1, value="Category Distribution")
    count_header = ws.cell(row=section_row, column=2, value="Course Count")
    for cell in (cat_header, count_header):
        cell.fill = SECTION_FILL
        cell.font = SECTION_FONT

    if stats.category_distribution:
        for offset, (category, count) in enumerate(stats.category_distribution.items(), start=1):
            r = section_row + offset
            _set_text(ws.cell(row=r, column=1), category)
            c_cell = ws.cell(row=r, column=2, value=count)
            c_cell.alignment = DEFAULT_ALIGN
    else:
        _set_text(ws.cell(row=section_row + 1, column=1), "No course candidates available")
        ws.cell(row=section_row + 1, column=2, value=0)

    _auto_size_columns(ws, min_width=24, max_width=60)


def export_catalog_to_excel(catalog: Catalog, output_path: Path) -> Path:
    """Export a Catalog into a structured 4-sheet Excel workbook (.xlsx)."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    workbook = Workbook()
    catalog_ws = workbook.active
    assert catalog_ws is not None
    catalog_ws.title = "Catalog"
    _write_catalog_sheet(catalog_ws, catalog.catalog_records)

    review_ws = workbook.create_sheet(title="Needs Review")
    _write_needs_review_sheet(review_ws, catalog.review_records)

    other_ws = workbook.create_sheet(title="Other Folders")
    _write_other_folders_sheet(other_ws, catalog.organizational_records)

    summary_ws = workbook.create_sheet(title="Summary")
    _write_summary_sheet(summary_ws, catalog)

    workbook.save(output_path)
    return output_path
