"""Heuristic identification of preliminary candidate status for folders.

Uses conservative structural heuristics to label obvious organizational
directories and clear course candidate names without forcing every folder into a category.
Actual intelligent categorization happens in Phase 4.
"""

import re
from urllib.parse import unquote

from course_atlas.extractor.models import CandidateStatus

# Known organizational folder names commonly found in web directories
ORGANIZATIONAL_NAMES = {
    "assets",
    "asset",
    "css",
    "js",
    "javascript",
    "images",
    "image",
    "img",
    "icons",
    "icon",
    "fonts",
    "font",
    "resources",
    "resource",
    "shared",
    "common",
    "static",
    "temp",
    "tmp",
    "public",
    "private",
    "dist",
    "build",
    "vendor",
    "node_modules",
    "lib",
    "libs",
    "library",
    "libraries",
    "includes",
    "inc",
    "scripts",
    "styles",
    "downloads",
    "uploads",
    "media",
    "backup",
    "backups",
    "logs",
    "config",
    "settings",
    "misc",
    "miscellaneous",
    # Per requirement: "A folder named Projects should not automatically be considered a course."
    "projects",
}

# Strong course indicators in the name (including common multilingual equivalents)
COURSE_INDICATOR_PATTERNS = [
    r"\bcourse\b",
    r"\bcourses\b",
    r"\bcours\b",  # French: Cours
    r"\bcurso\b",  # Spanish / Portuguese: Curso
    r"\bcursos\b",
    r"\bcor\b",
    r"\btutorial\b",
    r"\btutorials\b",
    r"\bbootcamp\b",
    r"\bmasterclass\b",
    r"\bcurriculum\b",
    r"\bworkshop\b",
    r"\blecture\b",
    r"\blectures\b",
    r"\bcomplete\s+guide\b",
    r"\bfor\s+beginners\b",
    r"\bfrom\s+scratch\b",
    r"\bzero\s+to\s+hero\b",
    r"\bcrash\s+course\b",
    r"\b101\b",
    r"教程",  # Chinese: Tutorial / Course
    r"课程",  # Chinese: Course
]


def normalize_folder_name(raw_name: str) -> str:
    """Produce a clean, decoded name for comparison purposes.

    Decodes URL-encoded entities (e.g. '%20' -> ' ') and strips surrounding
    whitespace and trailing slashes, leaving the original display name untouched for records.
    """
    decoded = unquote(raw_name)
    # Strip whitespace and trailing slashes repeatedly until clean
    stripped = decoded.strip().strip("/")
    # Replace multiple internal whitespace with single space
    return re.sub(r"\s+", " ", stripped).strip()


def determine_candidate_status(name: str) -> CandidateStatus:
    """Heuristically assign a preliminary status to an extracted folder.

    - Returns ORGANIZATIONAL for known utility/resource folders.
    - Returns POSSIBLE_COURSE for folders with explicit course terminology.
    - Returns UNKNOWN for names where classification is uncertain.

    Args:
        name: The folder name (display or href).

    Returns:
        CandidateStatus: PRELIMINARY assessment.
    """
    cleaned = normalize_folder_name(name).lower()

    if not cleaned:
        return CandidateStatus.UNKNOWN

    # Check organizational heuristics
    if cleaned in ORGANIZATIONAL_NAMES:
        return CandidateStatus.ORGANIZATIONAL

    # Check course indicator patterns
    for pattern in COURSE_INDICATOR_PATTERNS:
        if re.search(pattern, cleaned, re.IGNORECASE):
            return CandidateStatus.POSSIBLE_COURSE

    # Default to unknown: conservative approach that avoids guessing
    return CandidateStatus.UNKNOWN
