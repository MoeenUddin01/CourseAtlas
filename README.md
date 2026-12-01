# CourseAtlas

CourseAtlas is a Python application designed to discover, organize, and categorize online course and IT/Computer Science project directories from unorganized website sources into a structured catalog containing course names, categories, and original source URLs.

> **Current Status**: **Phase 5 — Catalog Generation & Export** completed.  
> **Strict Crawling Boundary**: CourseAtlas requests **only** the single URL explicitly supplied by the user. It **never** follows links into discovered folders, never recursively crawls, never inspects directory contents, and never downloads files. Gemini is used solely for classification; original source URLs are preserved unchanged and are **never** transmitted to Gemini. Export runs strictly on previously generated records with zero network or Gemini calls.

---

## Project Structure

```text
course-atlas/
├── src/
│   └── course_atlas/
│       ├── __init__.py
│       ├── main.py
│       ├── catalog/
│       │   ├── __init__.py
│       │   ├── catalog_builder.py
│       │   └── models.py
│       ├── config/
│       │   ├── __init__.py
│       │   ├── settings.py
│       │   └── taxonomy_loader.py
│       ├── core/
│       │   ├── __init__.py
│       │   └── logging.py
│       ├── exports/
│       │   ├── __init__.py
│       │   ├── csv_exporter.py
│       │   ├── excel_exporter.py
│       │   ├── export_manager.py
│       │   └── json_exporter.py
│       ├── extractor/
│       │   ├── __init__.py
│       │   ├── heuristics.py
│       │   ├── models.py
│       │   └── pipeline.py
│       ├── intelligence/
│       │   ├── __init__.py
│       │   ├── classification_models.py
│       │   ├── classifier.py
│       │   ├── gemini_client.py
│       │   └── prompts.py
│       └── scanner/
│           ├── __init__.py
│           ├── fetcher.py
│           ├── models.py
│           └── parser.py
├── tests/
│   ├── __init__.py
│   ├── test_catalog.py
│   ├── test_exports.py
│   ├── test_extractor.py
│   ├── test_intelligence.py
│   ├── test_main.py
│   ├── test_scanner.py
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

- **Python**: `>=3.14`
- **uv**: Python package and environment manager (`uv >= 0.11`)
- **Google Gemini API Key** (optional at startup, required only when running classification)

---

## Installation

Clone the repository and install dependencies using `uv`:

```bash
cd CourseAtlas
uv sync
```

This installs runtime (`pydantic-settings`, `PyYAML`, `httpx`, `beautifulsoup4`, `google-genai`, `openpyxl`) and dev dependencies (`pytest`, `ruff`).

---

## Environment Configuration

Configuration is managed using `pydantic-settings` with support for environment variables and `.env` files.

Copy the example configuration file:

```bash
cp .env.example .env
```

### Supported Configuration Variables

All environment variables can be set directly or with the `COURSE_ATLAS_` prefix:

| Variable | Default | Description |
|---|---|---|
| `COURSE_ATLAS_APP_NAME` | `CourseAtlas` | Name of the application |
| `COURSE_ATLAS_APP_VERSION` | `0.1.0` | Application version |
| `COURSE_ATLAS_ENVIRONMENT` | `development` | Runtime environment (`development`, `testing`, `production`) |
| `COURSE_ATLAS_LOG_LEVEL` | `INFO` | Console logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`) |
| `COURSE_ATLAS_CATEGORIES_PATH`| `config/categories.yaml` | Path to the taxonomy YAML configuration |
| `COURSE_ATLAS_HTTP_TIMEOUT_SECONDS` | `15.0` | Timeout in seconds for HTTP requests |
| `COURSE_ATLAS_MAX_RESPONSE_BYTES` | `10485760` | Maximum allowed HTTP response body size (default: 10 MB) |
| `COURSE_ATLAS_USER_AGENT` | `CourseAtlas/0.1.0 ...` | User-Agent string sent in HTTP request headers |
| `GEMINI_API_KEY` | *(None)* | Google Gemini API Key |
| `GEMINI_MODEL` | `gemini-2.5-flash-lite` | Gemini model name for structured classification |
| `COURSE_ATLAS_GEMINI_TIMEOUT_SECONDS` | `30.0` | Timeout in seconds for Gemini API requests |
| `COURSE_ATLAS_CLASSIFICATION_BATCH_SIZE` | `10` | Batch size for classification calls |
| `COURSE_ATLAS_OUTPUT_DIR` | `output` | Base directory for timestamped export folders |

*Note: The application starts normally even without `GEMINI_API_KEY`. An error is returned only if classification is explicitly requested with `--classify` while the key is absent.*

---

## Running the Application

### 1. View Application Startup Status
```bash
uv run course-atlas
# or: uv run python main.py
```

### 2. Scan and Extract Course Folders (Phases 1-3)
```bash
uv run course-atlas --url "https://example.com/courses/"
```

### 3. Scan, Extract, Classify, and Export Catalog (Phases 4-5)
```bash
uv run course-atlas --url "https://example.com/courses/" --classify --export
# Optional custom base directory:
uv run course-atlas --url "https://example.com/courses/" --classify --export --output-dir ./exports
```

Each export writes three files inside a unique timestamped directory (for example `output/2026-12-01_09-30-00/`):
- `course_catalog.xlsx` — 4 worksheets (`Catalog`, `Needs Review`, `Other Folders`, `Summary`) with clickable URLs, frozen headers, and filters.
- `course_catalog.csv` — UTF-8 (with BOM) flat table preserving Unicode and complete source URLs.
- `course_catalog.json` — UTF-8 JSON (`ensure_ascii=False`) with export metadata and structured records.


#### Example Output

```text
Scanning: https://example.com/courses/
============================================================
Requested URL               : https://example.com/courses/
Directory Listing           : Yes
Total Visible Entries       : 4
  - Total Directories       : 2
  - Total Files             : 1
  - Total Unknown           : 1
  - Possible Course Cands   : 1
  - Organizational Folders  : 1
  - Unclassified (Unknown)  : 0
  - Duplicate URLs Removed  : 0

Running Gemini Course Classification...
------------------------------------------------------------

Classification Summary:
  - Total Folders Received  : 2
  - Course Candidates       : 1
  - Organizational Skipped  : 1
  - Fallback / Unknown      : 0
  - Needs Review            : 0
  - API Failures            : 0

Classified Course Catalog:
------------------------------------------------------------
  1. Python Complete Course
     Original Name    : Python Complete Course/
     Category         : [01] Programming & Software Development
     Subcategory      : Python Development
     Tags             : Python, Beginner
     Title Language   : English
     Teaching Language: Unknown
     Confidence       : 0.98
     Reasoning        : Title explicitly refers to a comprehensive Python course.
     Clickable URL    : https://example.com/courses/Python%20Complete%20Course/

  2. Resources
     Original Name    : Resources/
     Category         : [10] Other Technology Topics
     Subcategory      : Developer Productivity & CLI Tools
     Tags             : Organizational
     Title Language   : English
     Teaching Language: Unknown
     Confidence       : 1.00
     Reasoning        : Identified as an organizational directory in Phase 3; skipped Gemini classification to save API cost.
     Clickable URL    : https://example.com/courses/Resources/

============================================================
Classification completed successfully. Original URLs and names strictly preserved.
No folders were entered, and URLs were never sent to Gemini.
```

---

## Running Tests

Execute the automated test suite with pytest:

```bash
uv run pytest
```

All tests run locally using mocked data and never make external network calls or consume Gemini API credits.

---

## Code Quality & Linting

Verify linting and code formatting using Ruff:

```bash
uv run ruff check .
uv run ruff format --check .
```
