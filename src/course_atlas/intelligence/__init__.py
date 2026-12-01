"""Intelligence package for CourseAtlas Phase 4.

Provides Google Gemini-powered course and project classification
strictly adhering to the external YAML taxonomy.
"""

from course_atlas.intelligence.classification_models import (
    ClassificationSummary,
    ClassifiedCourseRecord,
    GeminiBatchResponse,
    GeminiFolderClassification,
)
from course_atlas.intelligence.classifier import classify_folders
from course_atlas.intelligence.gemini_client import (
    GeminiAPIError,
    GeminiConfigurationError,
    classify_folders_with_gemini,
    get_gemini_client,
)

__all__ = [
    "ClassificationSummary",
    "ClassifiedCourseRecord",
    "GeminiAPIError",
    "GeminiBatchResponse",
    "GeminiConfigurationError",
    "GeminiFolderClassification",
    "classify_folders",
    "classify_folders_with_gemini",
    "get_gemini_client",
]
