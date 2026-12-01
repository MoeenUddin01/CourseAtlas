"""Taxonomy loader and validator for CourseAtlas.

Loads category definitions from config/categories.yaml dynamically.
Serves as the single source of truth for all main categories and subcategories.
"""

from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from course_atlas.core.logging import get_logger

logger = get_logger(__name__)


class CategoryDefinition(BaseModel):
    """Represents a single category and its allowed subcategories."""

    id: str = Field(..., description="Two-digit category identifier, e.g. '01'.")
    name: str = Field(..., description="Human-readable main category name.")
    description: str = Field(..., description="Scope and topics covered by category.")
    subcategories: list[str] = Field(
        default_factory=list,
        description="Allowed subcategories under this main category.",
    )


class Taxonomy(BaseModel):
    """Container for the loaded categories taxonomy."""

    categories: list[CategoryDefinition] = Field(
        default_factory=list,
        description="List of all defined main categories.",
    )

    def get_by_id(self, category_id: str) -> CategoryDefinition | None:
        """Look up a category by its identifier."""
        clean_id = category_id.strip()
        for cat in self.categories:
            if cat.id == clean_id:
                return cat
        return None

    def get_by_name(self, category_name: str) -> CategoryDefinition | None:
        """Look up a category by name (case-insensitive)."""
        clean_name = category_name.strip().lower()
        for cat in self.categories:
            if cat.name.strip().lower() == clean_name:
                return cat
        return None

    def is_valid_subcategory(self, category_id: str, subcategory: str) -> bool:
        """Check whether a subcategory belongs to the given category ID."""
        cat = self.get_by_id(category_id)
        if not cat:
            return False
        clean_sub = subcategory.strip().lower()
        return any(sub.strip().lower() == clean_sub for sub in cat.subcategories)

    def get_fallback_category(self) -> CategoryDefinition:
        """Return 'Other Technology Topics' as the default fallback."""
        fallback = self.get_by_name("Other Technology Topics")
        if fallback:
            return fallback
        # Fallback to the last category in the taxonomy if not found
        return self.categories[-1]


def load_taxonomy(yaml_path: Path | str) -> Taxonomy:
    """Load and validate taxonomy from YAML file.

    Args:
        yaml_path: Path to categories.yaml file.

    Returns:
        Taxonomy: Validated taxonomy model.

    Raises:
        FileNotFoundError: If the YAML file does not exist.
        ValueError: If YAML structure is invalid or categories are missing.
    """
    path = Path(yaml_path)
    if not path.exists():
        raise FileNotFoundError(f"Taxonomy file not found at {path}")

    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    if not isinstance(data, dict) or "categories" not in data:
        raise ValueError(f"Invalid taxonomy YAML at {path}: missing root 'categories' key")

    categories_raw = data["categories"]
    if not isinstance(categories_raw, list) or len(categories_raw) == 0:
        raise ValueError(f"Invalid taxonomy YAML at {path}: 'categories' must be a non-empty list")

    categories: list[CategoryDefinition] = []
    for i, item in enumerate(categories_raw, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Category entry {i} is not a valid dictionary")

        # Assign fallback formatted ID if missing (e.g. '01', '02')
        cat_id = str(item.get("id") or f"{i:02d}").zfill(2)
        categories.append(
            CategoryDefinition(
                id=cat_id,
                name=str(item.get("name", "")),
                description=str(item.get("description", "")),
                subcategories=list(item.get("subcategories", [])),
            )
        )

    logger.info("Successfully loaded %d categories from %s", len(categories), path)
    return Taxonomy(categories=categories)
