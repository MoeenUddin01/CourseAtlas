# CourseAtlas

CourseAtlas is a Python application designed to discover, organize, and categorize online course and IT/Computer Science project directories from unorganized website sources into a structured catalog containing course names, categories, and original source URLs.

> **Current Status**: **Phase 1 — Project Foundation** completed.  
> **Notice**: Website scraping, recursive crawling, course detection, LLM classification, and data exports are **not** implemented in this phase. The application currently establishes the environment, configuration management, logging, taxonomy definition, and project entry points.

---

## Project Structure

```text
course-atlas/
├── src/
│   └── course_atlas/
│       ├── __init__.py
│       ├── main.py
│       ├── config/
│       │   ├── __init__.py
│       │   └── settings.py
│       └── core/
│           ├── __init__.py
│           └── logging.py
├── tests/
│   ├── __init__.py
│   ├── test_main.py
│   └── test_settings.py
├── config/
│   └── categories.yaml
├── .env.example
├── .gitignore
├── pyproject.toml
├── README.md
└── uv.lock
```

---

## Prerequisites

- **Python**: `>=3.14` (installed on system)
- **uv**: Modern, fast Python package and environment manager (`uv >= 0.11`)

---

## Installation

Clone the repository and install dependencies using `uv`:

```bash
cd CourseAtlas
uv sync
```

This will automatically create a virtual environment in `.venv` and install all runtime and development dependencies according to `uv.lock`.

---

## Environment Configuration

Configuration is managed using `pydantic-settings` with support for environment variables and `.env` files.

Copy the example configuration file:

```bash
cp .env.example .env
```

### Supported Configuration Variables

All environment variables use the `COURSE_ATLAS_` prefix:

| Variable | Default | Description |
|---|---|---|
| `COURSE_ATLAS_APP_NAME` | `CourseAtlas` | Name of the application |
| `COURSE_ATLAS_APP_VERSION` | `0.1.0` | Application version |
| `COURSE_ATLAS_ENVIRONMENT` | `development` | Runtime environment (`development`, `testing`, `production`) |
| `COURSE_ATLAS_LOG_LEVEL` | `INFO` | Console logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`) |
| `COURSE_ATLAS_CATEGORIES_PATH`| `config/categories.yaml` | Path to the taxonomy YAML configuration |
| `COURSE_ATLAS_LLM_API_KEY` | *(None)* | Optional placeholder for future LLM integration (never logged or hardcoded) |

*Note: An API key is not required to run Phase 1.*

---

## Running the Application

You can run CourseAtlas either via `uv run` with the installed entrypoint script or directly with python:

```bash
# Using project CLI command
uv run course-atlas

# Or directly through main.py
uv run python main.py
```

### Expected Output

```text
2026-11-30 20:29:52 | INFO     | course_atlas:main:17 - Initializing CourseAtlas v0.1.0...
2026-11-30 20:29:52 | INFO     | course_atlas:main:18 - Environment: development
2026-11-30 20:29:52 | INFO     | course_atlas:main:19 - Categories config path: config/categories.yaml
=== CourseAtlas (v0.1.0) ===
Environment: development
Startup completed successfully. Phase 1 foundation is operational.
```

---

## Running Tests

Execute the automated test suite with pytest:

```bash
uv run pytest
```

---

## Code Quality & Linting

Run Ruff to verify linting and code formatting:

```bash
# Check code style and rules
uv run ruff check .

# Check formatting compliance
uv run ruff format --check .
```
