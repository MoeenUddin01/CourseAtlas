from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from course_atlas.config.settings import Settings, get_settings


def test_default_settings():
    """Verify that default settings instantiate with expected defaults."""
    settings = Settings(_env_file=None)
    assert settings.app_name == "CourseAtlas"
    assert settings.app_version == "0.1.0"
    assert settings.environment == "development"
    assert settings.log_level == "INFO"
    assert settings.categories_path == Path("config/categories.yaml")
    assert settings.output_dir == Path("output")
    assert settings.review_confidence_threshold == 0.7
    assert settings.llm_api_key is None
    assert settings.gemini_api_key is None


def test_settings_env_override(monkeypatch: pytest.MonkeyPatch):
    """Verify that environment variables with COURSE_ATLAS_ prefix override defaults."""
    monkeypatch.setenv("COURSE_ATLAS_APP_NAME", "CustomAtlas")
    monkeypatch.setenv("COURSE_ATLAS_ENVIRONMENT", "production")
    monkeypatch.setenv("COURSE_ATLAS_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("COURSE_ATLAS_CATEGORIES_PATH", "custom/categories.yaml")
    monkeypatch.setenv("COURSE_ATLAS_LLM_API_KEY", "secret-test-key-123")

    settings = Settings()
    assert settings.app_name == "CustomAtlas"
    assert settings.environment == "production"
    assert settings.log_level == "DEBUG"
    assert settings.categories_path == Path("custom/categories.yaml")
    assert settings.llm_api_key is not None
    assert settings.llm_api_key.get_secret_value() == "secret-test-key-123"


def test_settings_validation_invalid_environment():
    """Verify that invalid environment values are rejected."""
    with pytest.raises(ValidationError):
        Settings(environment="invalid-env")  # type: ignore[arg-type]


def test_settings_validation_invalid_log_level():
    """Verify that invalid log level values are rejected."""
    with pytest.raises(ValidationError):
        Settings(log_level="VERBOSE")  # type: ignore[arg-type]


def test_get_settings_caching():
    """Verify that get_settings() returns a cached instance."""
    s1 = get_settings()
    s2 = get_settings()
    assert s1 is s2


def test_categories_yaml_loading_and_structure():
    """Verify that the categories.yaml file exists, is valid YAML, and conforms to taxonomy."""
    settings = Settings()
    config_file = settings.categories_path
    assert config_file.exists(), f"Categories file not found at {config_file}"

    with config_file.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    assert isinstance(data, dict), "Categories data root must be a dict"
    assert "categories" in data, "Categories key missing in YAML"
    categories = data["categories"]
    assert isinstance(categories, list), "categories must be a list"
    assert len(categories) >= 10, "Expected at least 10 categories"

    expected_category_names = [
        "Programming & Software Development",
        "Artificial Intelligence & Machine Learning",
        "Data Science & Analytics",
        "Cybersecurity & Ethical Hacking",
        "Networking & IT Infrastructure",
        "Cloud Computing & DevOps",
        "Robotics & Embedded Systems",
        "Computer Science Fundamentals",
        "Game Development & Graphics",
        "Other Technology Topics",
    ]

    found_names = [cat["name"] for cat in categories if "name" in cat]
    for expected in expected_category_names:
        assert expected in found_names, (
            f"Expected category '{expected}' not found in categories.yaml"
        )

    for cat in categories:
        assert "name" in cat and isinstance(cat["name"], str)
        assert "description" in cat and isinstance(cat["description"], str)
        assert "subcategories" in cat and isinstance(cat["subcategories"], list)
        assert len(cat["subcategories"]) > 0, f"Category '{cat['name']}' has no subcategories"
