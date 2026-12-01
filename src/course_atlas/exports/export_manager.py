"""Export manager coordinating output directories and multi-format catalog exports."""

from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, Field

from course_atlas.catalog.models import Catalog
from course_atlas.config.settings import Settings, get_settings
from course_atlas.core.logging import get_logger
from course_atlas.exports.csv_exporter import export_catalog_to_csv
from course_atlas.exports.excel_exporter import export_catalog_to_excel
from course_atlas.exports.json_exporter import export_catalog_to_json

logger = get_logger(__name__)

EXCEL_FILENAME = "course_catalog.xlsx"
CSV_FILENAME = "course_catalog.csv"
JSON_FILENAME = "course_catalog.json"


class ExportResult(BaseModel):
    """Summary of generated export files and target directory."""

    output_directory: Path = Field(
        ...,
        description="Timestamped folder containing exported files.",
    )
    excel_path: Path = Field(
        ...,
        description="Path to generated Excel (.xlsx) catalog.",
    )
    csv_path: Path = Field(
        ...,
        description="Path to generated CSV (.csv) catalog.",
    )
    json_path: Path = Field(
        ...,
        description="Path to generated JSON (.json) catalog.",
    )
    exported_at: datetime = Field(
        ...,
        description="UTC timestamp of when the export was executed.",
    )
    total_records: int = Field(
        ...,
        description="Total number of catalog records included in the export.",
    )


def create_timestamped_run_dir(
    base_output_dir: Path,
    run_time: datetime | None = None,
) -> Path:
    """Create a unique timestamped run folder inside base_output_dir.

    Appends an incremental suffix if a folder for the same second already exists,
    ensuring prior exports are never overwritten.
    """
    base_output_dir.mkdir(parents=True, exist_ok=True)
    local_time = run_time or datetime.now()
    base_stamp = local_time.strftime("%Y-%m-%d_%H-%M-%S")

    candidate = base_output_dir / base_stamp
    counter = 1
    while candidate.exists():
        candidate = base_output_dir / f"{base_stamp}_{counter:02d}"
        counter += 1

    candidate.mkdir(parents=True, exist_ok=False)
    return candidate


_SRC_DIR = Path(__file__).resolve().parents[2]


def _ensure_outside_source_tree(target_dir: Path) -> None:
    """Reject export paths located inside the application source directory."""
    resolved_target = target_dir.resolve()
    if resolved_target == _SRC_DIR or resolved_target.is_relative_to(_SRC_DIR):
        raise ValueError(
            f"Refusing to write exported files inside source directory: {resolved_target}"
        )


def export_catalog(
    catalog: Catalog,
    output_dir: Path | None = None,
    settings: Settings | None = None,
) -> ExportResult:
    """Export a built Catalog to Excel, CSV, and JSON inside a timestamped directory.

    This workflow operates strictly on already-built catalog records and never
    performs HTTP requests, folder crawling, or Gemini API calls.
    """
    cfg = settings or get_settings()
    base_dir = output_dir if output_dir is not None else cfg.output_dir
    _ensure_outside_source_tree(base_dir)

    run_dir = create_timestamped_run_dir(base_dir)
    exported_at = datetime.now(UTC)

    excel_path = export_catalog_to_excel(catalog, run_dir / EXCEL_FILENAME)
    csv_path = export_catalog_to_csv(catalog, run_dir / CSV_FILENAME)
    json_path = export_catalog_to_json(
        catalog,
        run_dir / JSON_FILENAME,
        exported_at=exported_at,
        application_name=cfg.app_name,
    )

    logger.info("Catalog exported to %s (%d records)", run_dir, len(catalog.records))

    return ExportResult(
        output_directory=run_dir,
        excel_path=excel_path,
        csv_path=csv_path,
        json_path=json_path,
        exported_at=exported_at,
        total_records=len(catalog.records),
    )
