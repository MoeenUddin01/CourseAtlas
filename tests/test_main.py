import pytest

from course_atlas.config.settings import get_settings
from course_atlas.core.logging import get_logger, setup_logging
from course_atlas.main import main


def test_main_execution(capsys: pytest.CaptureFixture[str]):
    """Verify that main runs and exits cleanly with 0 and prints startup message."""
    get_settings.cache_clear()
    exit_code = main()
    assert exit_code == 0

    captured = capsys.readouterr()
    assert "=== CourseAtlas (v0.1.0) ===" in captured.out
    assert "Startup completed successfully. Phase 1 foundation is operational." in captured.out


def test_logging_initialization(capsys: pytest.CaptureFixture[str]):
    """Verify that logging initializes and logs formatted messages."""
    setup_logging("DEBUG")
    logger = get_logger("test_logger")

    logger.debug("Test debug message")
    logger.info("Test info message")

    captured = capsys.readouterr()
    assert "DEBUG" in captured.out
    assert "test_logger" in captured.out
    assert "Test debug message" in captured.out
    assert "INFO" in captured.out
    assert "Test info message" in captured.out


def test_logging_level_filtering(capsys: pytest.CaptureFixture[str]):
    """Verify that messages below configured level are filtered out."""
    setup_logging("WARNING")
    logger = get_logger("filtered_logger")

    logger.info("Should not appear")
    logger.warning("Should appear")

    captured = capsys.readouterr()
    assert "Should not appear" not in captured.out
    assert "Should appear" in captured.out


def test_sensitive_information_not_logged_by_default(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
):
    """Verify that main execution does not print or log the secret LLM key."""
    monkeypatch.setenv("COURSE_ATLAS_LLM_API_KEY", "super-secret-key-xyz")
    get_settings.cache_clear()

    exit_code = main()
    assert exit_code == 0

    captured = capsys.readouterr()
    assert "super-secret-key-xyz" not in captured.out
    assert "super-secret-key-xyz" not in captured.err
