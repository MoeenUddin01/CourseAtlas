"""Tests for Phase 4 Gemini-Powered Course Classification."""

import pytest
from pydantic import ValidationError

from course_atlas.config.settings import Settings
from course_atlas.config.taxonomy_loader import CategoryDefinition, Taxonomy, load_taxonomy
from course_atlas.extractor.models import CandidateStatus, ExtractedFolder, ExtractionSummary
from course_atlas.intelligence.classification_models import (
    GeminiBatchResponse,
    GeminiFolderClassification,
)
from course_atlas.intelligence.classifier import classify_folders
from course_atlas.intelligence.gemini_client import (
    GeminiConfigurationError,
    get_gemini_client,
)
from course_atlas.intelligence.prompts import (
    build_classification_system_prompt,
    build_user_classification_prompt,
)
from course_atlas.main import main

# Sample Mock Taxonomy for Tests


@pytest.fixture
def mock_taxonomy() -> Taxonomy:
    return Taxonomy(
        categories=[
            CategoryDefinition(
                id="01",
                name="Programming & Software Development",
                description="Software engineering, apps, programming.",
                subcategories=["Python Development", "Web Development"],
            ),
            CategoryDefinition(
                id="02",
                name="Artificial Intelligence & Machine Learning",
                description="AI, machine learning, deep learning.",
                subcategories=["Machine Learning Fundamentals", "Deep Learning & Neural Networks"],
            ),
            CategoryDefinition(
                id="10",
                name="Other Technology Topics",
                description="Emerging disciplines and miscellaneous.",
                subcategories=["Developer Productivity & CLI Tools", "Technical Writing"],
            ),
        ]
    )


# 1. Configuration & Client Tests


def test_missing_api_key_raises_configuration_error(monkeypatch: pytest.MonkeyPatch):
    """Verify missing API key raises GeminiConfigurationError when creating client."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("COURSE_ATLAS_GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("COURSE_ATLAS_LLM_API_KEY", raising=False)

    settings = Settings(gemini_api_key=None)
    with pytest.raises(GeminiConfigurationError, match="Gemini API key is missing"):
        get_gemini_client(settings)


def test_gemini_client_configuration():
    """Verify that get_gemini_client instantiates properly when key is present."""
    settings = Settings(
        gemini_api_key="test-mock-key-12345",  # pragma: allowlist secret
        gemini_model="gemini-2.5-flash",
    )
    client = get_gemini_client(settings)
    assert client is not None


def test_application_starts_cleanly_without_api_key(capsys: pytest.CaptureFixture[str]):
    """Verify that CourseAtlas still starts normally without requiring an API key."""
    exit_code = main([])
    assert exit_code == 0
    captured = capsys.readouterr()
    assert "Startup completed successfully." in captured.out


# 2. Taxonomy Loader Tests


def test_load_taxonomy_from_yaml():
    """Verify loading taxonomy from the project's config/categories.yaml."""
    taxonomy = load_taxonomy("config/categories.yaml")
    assert len(taxonomy.categories) >= 10

    cat_01 = taxonomy.get_by_id("01")
    assert cat_01 is not None
    assert cat_01.name == "Programming & Software Development"
    assert "Python Development" in cat_01.subcategories

    cat_02 = taxonomy.get_by_id("02")
    assert cat_02 is not None
    assert cat_02.name == "Artificial Intelligence & Machine Learning"

    fallback = taxonomy.get_fallback_category()
    assert fallback.id == "10"
    assert fallback.name == "Other Technology Topics"


def test_load_taxonomy_nonexistent_file():
    with pytest.raises(FileNotFoundError):
        load_taxonomy("nonexistent/path/categories.yaml")


# 3. Prompt Building & URL Exclusion Verification


def test_prompts_do_not_contain_urls(mock_taxonomy: Taxonomy):
    """Explicitly verify that folder URLs are never included in prompts sent to Gemini."""
    system_prompt = build_classification_system_prompt(mock_taxonomy)
    assert "http://" not in system_prompt
    assert "https://" not in system_prompt

    folder_names = ["Python Complete Course", "Deep Learning Tutorial"]
    user_prompt = build_user_classification_prompt(folder_names)

    assert "http://" not in user_prompt
    assert "https://" not in user_prompt
    assert "Python Complete Course" in user_prompt
    assert "Deep Learning Tutorial" in user_prompt


# 4. Mocked Classification Tests


def test_successful_classification_with_mocked_client(mock_taxonomy: Taxonomy):
    """Verify successful classification workflow with mocked Gemini client."""
    folder = ExtractedFolder(
        original_name="Deep Learning with PyTorch/",
        original_href="Deep%20Learning%20with%20PyTorch/",
        source_url="https://example.com/courses/Deep%20Learning%20with%20PyTorch/",
        preliminary_status=CandidateStatus.POSSIBLE_COURSE,
    )
    extraction_summary = ExtractionSummary(folders=[folder])

    # Create mock response
    mock_batch = GeminiBatchResponse(
        classifications=[
            GeminiFolderClassification(
                folder_name="Deep Learning with PyTorch/",
                course_title="Deep Learning with PyTorch",
                main_category_id="02",
                subcategory="Deep Learning & Neural Networks",
                tags=["PyTorch", "Deep Learning"],
                title_language="English",
                teaching_language="Unknown",
                confidence=0.98,
                reasoning="Explicitly references PyTorch deep learning course.",
                needs_review=False,
            )
        ]
    )

    class MockModels:
        def generate_content(self, *args, **kwargs):
            class MockResponse:
                parsed = mock_batch
                text = mock_batch.model_dump_json()

            return MockResponse()

    class MockClient:
        models = MockModels()

    summary = classify_folders(
        extraction_summary=extraction_summary,
        taxonomy=mock_taxonomy,
        client=MockClient(),
        settings=Settings(gemini_api_key="mock-key"),
    )

    assert summary.total_folders_received == 1
    assert summary.classified_course_candidates == 1
    assert summary.records_requiring_review == 0
    assert summary.api_failures == 0

    record = summary.records[0]
    # Proof: Original name, href, and URL are strictly preserved
    assert record.original_name == "Deep Learning with PyTorch/"
    assert record.original_href == "Deep%20Learning%20with%20PyTorch/"
    assert record.source_url == "https://example.com/courses/Deep%20Learning%20with%20PyTorch/"
    assert record.course_title == "Deep Learning with PyTorch"
    assert record.main_category_id == "02"
    assert record.main_category_name == "Artificial Intelligence & Machine Learning"
    assert record.subcategory == "Deep Learning & Neural Networks"
    assert record.title_language == "English"
    assert record.teaching_language == "Unknown"
    assert record.confidence == 0.98
    assert record.needs_review is False


def test_language_rules_arabic_title_urdu_teaching(mock_taxonomy: Taxonomy):
    """Test strict language rules: Arabic title with explicit Urdu instruction."""
    folder = ExtractedFolder(
        original_name="دورة Python باللغة الأردية/",
        original_href="arabic_urdu_python/",
        source_url="https://example.com/courses/arabic_urdu_python/",
        preliminary_status=CandidateStatus.POSSIBLE_COURSE,
    )
    extraction_summary = ExtractionSummary(folders=[folder])

    mock_batch = GeminiBatchResponse(
        classifications=[
            GeminiFolderClassification(
                folder_name="دورة Python باللغة الأردية/",
                course_title="Python Course in Urdu",
                main_category_id="01",
                subcategory="Python Development",
                tags=["Python"],
                title_language="Arabic",
                teaching_language="Urdu",  # Explicitly mentioned in title ("باللغة الأردية")
                confidence=0.95,
                reasoning="Arabic title explicitly states course is taught in Urdu.",
                needs_review=False,
            )
        ]
    )

    class MockClient:
        class models:
            @staticmethod
            def generate_content(*args, **kwargs):
                class Resp:
                    parsed = mock_batch

                return Resp()

    summary = classify_folders(
        extraction_summary=extraction_summary,
        taxonomy=mock_taxonomy,
        client=MockClient(),
        settings=Settings(gemini_api_key="mock-key"),
    )

    record = summary.records[0]
    assert record.title_language == "Arabic"
    assert record.teaching_language == "Urdu"


def test_language_rules_teaching_language_unknown(mock_taxonomy: Taxonomy):
    """Verify teaching language remains Unknown when not explicitly stated."""
    folder = ExtractedFolder(
        original_name="Python Full Course/",
        original_href="python_course/",
        source_url="https://example.com/courses/python_course/",
        preliminary_status=CandidateStatus.POSSIBLE_COURSE,
    )
    extraction_summary = ExtractionSummary(folders=[folder])

    mock_batch = GeminiBatchResponse(
        classifications=[
            GeminiFolderClassification(
                folder_name="Python Full Course/",
                course_title="Python Full Course",
                main_category_id="01",
                subcategory="Python Development",
                tags=["Python"],
                title_language="English",
                teaching_language="Unknown",  # Strict requirement
                confidence=0.90,
                reasoning="No explicit teaching language stated in title.",
                needs_review=False,
            )
        ]
    )

    class MockClient:
        class models:
            @staticmethod
            def generate_content(*args, **kwargs):
                class Resp:
                    parsed = mock_batch

                return Resp()

    summary = classify_folders(
        extraction_summary=extraction_summary,
        taxonomy=mock_taxonomy,
        client=MockClient(),
        settings=Settings(gemini_api_key="mock-key"),
    )

    record = summary.records[0]
    assert record.title_language == "English"
    assert record.teaching_language == "Unknown"


def test_organizational_folders_skipped_to_save_cost(mock_taxonomy: Taxonomy):
    """Verify organizational folders are skipped from Gemini API calls to save cost."""
    org_folder = ExtractedFolder(
        original_name="Resources/",
        original_href="Resources/",
        source_url="https://example.com/courses/Resources/",
        preliminary_status=CandidateStatus.ORGANIZATIONAL,
    )
    extraction_summary = ExtractionSummary(folders=[org_folder])

    # If client is called, raise an error to prove it was skipped!
    class FailIfCalledClient:
        class models:
            @staticmethod
            def generate_content(*args, **kwargs):
                raise AssertionError("Gemini API was called for an organizational folder!")

    summary = classify_folders(
        extraction_summary=extraction_summary,
        taxonomy=mock_taxonomy,
        client=FailIfCalledClient(),
        settings=Settings(gemini_api_key="mock-key"),
    )

    assert summary.total_folders_received == 1
    assert summary.organizational_folders_skipped == 1
    assert summary.classified_course_candidates == 0

    record = summary.records[0]
    assert record.original_name == "Resources/"
    assert "skipped Gemini classification" in record.reasoning
    assert record.confidence == 1.0


def test_invalid_category_id_fallback_and_review(mock_taxonomy: Taxonomy):
    """Verify unknown category ID falls back to category 10 and flags needs_review."""
    folder = ExtractedFolder(
        original_name="Weird Topic/",
        original_href="weird/",
        source_url="https://example.com/courses/weird/",
        preliminary_status=CandidateStatus.UNKNOWN,
    )
    extraction_summary = ExtractionSummary(folders=[folder])

    mock_batch = GeminiBatchResponse(
        classifications=[
            GeminiFolderClassification(
                folder_name="Weird Topic/",
                course_title="Weird Topic",
                main_category_id="99",  # Invalid ID not in taxonomy!
                subcategory="Unknown Subcategory",
                tags=[],
                confidence=0.40,
                reasoning="Uncertain topic.",
                needs_review=True,
            )
        ]
    )

    class MockClient:
        class models:
            @staticmethod
            def generate_content(*args, **kwargs):
                class Resp:
                    parsed = mock_batch

                return Resp()

    summary = classify_folders(
        extraction_summary=extraction_summary,
        taxonomy=mock_taxonomy,
        client=MockClient(),
        settings=Settings(gemini_api_key="mock-key"),
    )

    record = summary.records[0]
    # Proof: Fallback category 10 used and flagged for review
    assert record.main_category_id == "10"
    assert record.main_category_name == "Other Technology Topics"
    assert record.needs_review is True
    assert "unmapped category ID '99'" in record.reasoning


def test_invalid_subcategory_flagged_for_review(mock_taxonomy: Taxonomy):
    """Verify that an invalid subcategory under a valid category is flagged for review."""
    folder = ExtractedFolder(
        original_name="Python Automation/",
        original_href="py_auto/",
        source_url="https://example.com/courses/py_auto/",
        preliminary_status=CandidateStatus.POSSIBLE_COURSE,
    )
    extraction_summary = ExtractionSummary(folders=[folder])

    mock_batch = GeminiBatchResponse(
        classifications=[
            GeminiFolderClassification(
                folder_name="Python Automation/",
                course_title="Python Automation",
                main_category_id="01",  # Valid category
                subcategory="Cooking with Python",  # Invalid subcategory!
                tags=["Python"],
                confidence=0.85,
                reasoning="Valid python topic.",
                needs_review=False,
            )
        ]
    )

    class MockClient:
        class models:
            @staticmethod
            def generate_content(*args, **kwargs):
                class Resp:
                    parsed = mock_batch

                return Resp()

    summary = classify_folders(
        extraction_summary=extraction_summary,
        taxonomy=mock_taxonomy,
        client=MockClient(),
        settings=Settings(gemini_api_key="mock-key"),
    )

    record = summary.records[0]
    assert record.main_category_id == "01"
    assert record.needs_review is True
    assert "Subcategory 'Cooking with Python' not in taxonomy" in record.reasoning


def test_confidence_score_validation():
    """Verify Pydantic validation rejects confidence outside [0.0, 1.0]."""
    with pytest.raises(ValidationError):
        GeminiFolderClassification(
            folder_name="Test",
            course_title="Test",
            main_category_id="01",
            subcategory="Python Development",
            confidence=1.5,  # Invalid: > 1.0
            reasoning="Invalid confidence test",
        )

    with pytest.raises(ValidationError):
        GeminiFolderClassification(
            folder_name="Test",
            course_title="Test",
            main_category_id="01",
            subcategory="Python Development",
            confidence=-0.1,  # Invalid: < 0.0
            reasoning="Invalid confidence test",
        )


def test_api_failure_handling(mock_taxonomy: Taxonomy):
    """Verify API failure preserves record with error message and needs_review=True."""
    folder = ExtractedFolder(
        original_name="Machine Learning Course/",
        original_href="ml_course/",
        source_url="https://example.com/courses/ml_course/",
        preliminary_status=CandidateStatus.POSSIBLE_COURSE,
    )
    extraction_summary = ExtractionSummary(folders=[folder])

    class FailingClient:
        class models:
            @staticmethod
            def generate_content(*args, **kwargs):
                raise RuntimeError("503 Service Unavailable")

    summary = classify_folders(
        extraction_summary=extraction_summary,
        taxonomy=mock_taxonomy,
        client=FailingClient(),
        settings=Settings(gemini_api_key="mock-key"),
    )

    assert summary.api_failures == 1
    record = summary.records[0]
    assert record.original_name == "Machine Learning Course/"
    assert record.source_url == "https://example.com/courses/ml_course/"
    assert record.needs_review is True
    assert "503 Service Unavailable" in (record.error_message or "")


def test_cli_with_classify_flag(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
):
    """Test full CLI flow with --url and --classify."""
    """Test full CLI flow with --url and --classify."""
    html_sample = """<html><head><title>Index of /courses</title></head><body>
<table>
<tr><td><a href="Python%20Bootcamp/">Python Bootcamp/</a></td></tr>
<tr><td><a href="Resources/">Resources/</a></td></tr>
</table></body></html>"""

    target_url = "https://example.com/courses/"

    def mock_fetch(url, **kwargs):
        return html_sample, target_url

    monkeypatch.setattr("course_atlas.scanner.fetch_page", mock_fetch)

    # Mock classify_folders
    mock_batch = GeminiBatchResponse(
        classifications=[
            GeminiFolderClassification(
                folder_name="Python Bootcamp/",
                course_title="Python Bootcamp",
                main_category_id="01",
                subcategory="Python Development",
                tags=["Python", "Bootcamp"],
                confidence=0.97,
                reasoning="Clear Python bootcamp course.",
            )
        ]
    )

    def mock_gemini_call(*args, **kwargs):
        return mock_batch

    monkeypatch.setattr(
        "course_atlas.intelligence.classifier.classify_folders_with_gemini",
        mock_gemini_call,
    )

    monkeypatch.setenv("GEMINI_API_KEY", "mock-gemini-key")
    exit_code = main(["--url", target_url, "--classify"])
    assert exit_code == 0

    captured = capsys.readouterr()
    assert "Running Gemini Course Classification..." in captured.out
    assert "Classified Course Catalog:" in captured.out
    assert "Python Bootcamp" in captured.out
    assert "Clickable URL    : https://example.com/courses/Python%20Bootcamp/" in captured.out
    assert "No folders were entered, and URLs were never sent to Gemini." in captured.out
