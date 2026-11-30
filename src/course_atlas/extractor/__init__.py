"""Extractor package for CourseAtlas Phase 3.

Provides folder record extraction, normalization, conservative duplicate URL handling,
and preliminary candidate status identification.
"""

from course_atlas.extractor.heuristics import (
    determine_candidate_status,
    normalize_folder_name,
)
from course_atlas.extractor.models import (
    CandidateStatus,
    ExtractedFolder,
    ExtractionSummary,
)
from course_atlas.extractor.pipeline import extract_folders

__all__ = [
    "CandidateStatus",
    "ExtractedFolder",
    "ExtractionSummary",
    "determine_candidate_status",
    "extract_folders",
    "normalize_folder_name",
]
