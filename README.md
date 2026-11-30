# CourseAtlas

CourseAtlas is a Python application designed to discover, organize, and categorize online course and IT/Computer Science project directories from unorganized website sources into a structured catalog containing course names, categories, and original source URLs.

> **Current Status**: **Phase 3 — Folder Extraction & Course Candidate Identification** completed.  
> **Strict Crawling Boundary**: CourseAtlas requests **only** the single URL explicitly supplied by the user. It **never** follows links into discovered folders, never recursively crawls, never inspects directory contents, and never downloads files. LLM categorization and exports are deferred to subsequent phases.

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
│       ├── core/
│       │   ├── __init__.py
│       │   └── logging.py
│       ├── extractor/
│       │   ├── __init__.py
│       │   ├── heuristics.py
│       │   ├── models.py
│       │   └── pipeline.py
│       └── scanner/
│           ├── __init__.py
│           ├── fetcher.py
│           ├── models.py
│           └── parser.py
├── tests/
│   ├── __init__.py
│   ├── test_extractor.py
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

---

## Installation

Clone the repository and install dependencies using `uv`:

```bash
cd CourseAtlas
uv sync
```

This creates `.venv` and installs runtime (`pydantic-settings`, `PyYAML`, `httpx`, `beautifulsoup4`) and development dependencies (`pytest`, `ruff`).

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
| `COURSE_ATLAS_HTTP_TIMEOUT_SECONDS` | `15.0` | Timeout in seconds for HTTP requests |
| `COURSE_ATLAS_MAX_RESPONSE_BYTES` | `10485760` | Maximum allowed HTTP response body size (default: 10 MB) |
| `COURSE_ATLAS_USER_AGENT` | `CourseAtlas/0.1.0 ...` | User-Agent string sent in HTTP request headers |
| `COURSE_ATLAS_LLM_API_KEY` | *(None)* | Optional placeholder for future LLM integration |

---

## Running the Application

### 1. View Application Startup Status
```bash
uv run course-atlas
# or: uv run python main.py
```

### 2. Scan and Extract Course Folders
```bash
uv run course-atlas --url "https://example.com/courses/"
```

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

Extracted Folder Records:
------------------------------------------------------------
  1. [POSSIBLE_COURSE]   Python Complete Course/
     Original Href: Python%20Complete%20Course/
     Clickable URL: https://example.com/courses/Python%20Complete%20Course/
     Modified     : 2024-03-10 14:22
     Size         : -
  2. [ORGANIZATIONAL]    Resources/
     Original Href: Resources/
     Clickable URL: https://example.com/courses/Resources/
     Modified     : 2024-03-01 10:00
============================================================
Scan and folder extraction completed. No folders were entered or followed.
```

---

## Running Tests

Execute the automated test suite with pytest:

```bash
uv run pytest
```

The test suite tests:
- Folder extraction, Unicode name handling, URL-encoded character decoding, and metadata preservation.
- Conservative duplicate URL handling (only merging identical URLs, never distinct URLs with identical names).
- Proof that extraction makes zero network calls and never follows discovered links.

---

## Code Quality & Linting

Verify linting and code formatting using Ruff:

```bash
uv run ruff check .
uv run ruff format --check .
```
