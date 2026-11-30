# CourseAtlas

CourseAtlas is a Python application designed to discover, organize, and categorize online course and IT/Computer Science project directories from unorganized website sources into a structured catalog containing course names, categories, and original source URLs.

> **Current Status**: **Phase 2 — Website Directory Scanner** completed.  
> **Strict Crawling Boundary**: CourseAtlas requests **only** the single URL explicitly supplied by the user. It **never** follows links into discovered folders, never recursively crawls, never inspects directory contents, and never downloads files. LLM integration and exports are deferred to subsequent phases.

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
│       └── scanner/
│           ├── __init__.py
│           ├── fetcher.py
│           ├── models.py
│           └── parser.py
├── tests/
│   ├── __init__.py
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

### 2. Scan a Website Directory
```bash
uv run course-atlas --url "https://example.com/courses/"
```

#### Example Output

```text
Scanning: https://example.com/courses/
============================================================
Requested URL    : https://example.com/courses/
Directory Listing: Yes
Total Entries    : 4
  - Folders      : 2
  - Files        : 1
  - Unknown      : 1

Discovered Entries:
------------------------------------------------------------
  1. [DIRECTORY] python-fundamentals/ (modified=2024-03-10 14:22)
     Original Href: python-fundamentals/
     Resolved URL : https://example.com/courses/python-fundamentals/
  2. [DIRECTORY] machine-learning-101/ (modified=2024-03-11 09:15)
     Original Href: machine-learning-101/
     Resolved URL : https://example.com/courses/machine-learning-101/
  3. [FILE     ] syllabus.pdf (size=1.2M, modified=2024-03-01 10:00)
     Original Href: syllabus.pdf
     Resolved URL : https://example.com/courses/syllabus.pdf
  4. [UNKNOWN  ] notes (size=45K, modified=2024-03-02 11:00)
     Original Href: notes
     Resolved URL : https://example.com/courses/notes
============================================================
Scan completed successfully. No folders were entered or followed.
```

---

## Running Tests

Execute the automated test suite with pytest:

```bash
uv run pytest
```

The test suite includes tests proving that **only** the user-supplied URL is requested, and discovered folders/links are **never** followed or crawled.

---

## Code Quality & Linting

Verify linting and code formatting using Ruff:

```bash
uv run ruff check .
uv run ruff format --check .
```
