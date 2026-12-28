# Purdue Assistant

A personal academic assistant for Purdue University D2L Brightspace, built with the Model Context Protocol (MCP). It exposes academic tools that allow MCP-compatible AI assistants (such as ChatGPT) to retrieve course information, assignments, grades, and other academic data on your behalf.

This is a personal project and portfolio piece, developed incrementally with a focus on clean architecture and security.

> **Current state:** The server exposes six working tools backed by a local sample data file containing fictional Purdue courses. Configuration and an HTTP client skeleton for the Brightspace API are in place. Official Brightspace API access requires university administrator approval — see `docs/brightspace-integration.md` for the full picture.

---

## Available MCP tools

| Tool | Arguments | Description |
|---|---|---|
| `get_server_status` | — | Returns application name, version, and running status. |
| `echo` | `message: str` | Returns the message unchanged. Use to verify connectivity. |
| `get_all_courses` | — | Returns all course records regardless of enrollment status. |
| `get_enrolled_courses` | — | Returns only currently enrolled courses. |
| `get_course_details` | `course_id: str` | Returns a single course by its unique ID. |
| `get_courses_by_semester` | `semester: str` | Returns all courses for a given semester. Case-insensitive. |

All academic tools read from a local sample fixture. **They do not connect to Brightspace.**

---

## Data models

### Why Pydantic instead of raw dictionaries

The data provider used to return plain Python dicts. The problem with dicts is that there are no guarantees: a missing key, a negative number stored as a string, or an unrecognised status value all pass through silently until they cause a confusing failure somewhere downstream.

Pydantic models fix this at the point where data enters the application:

- **Validation on construction** — a `ValidationError` is raised immediately when a record is parsed, naming exactly which field failed and why.
- **Type safety** — after parsing, every field is the type its annotation declares. `course.credits` is always an `int`.
- **Serialisation** — `course.model_dump()` converts a validated object back to a plain dict for JSON output, with no manual field mapping.
- **Self-documenting** — the model class is the authoritative description of a course record, readable at a glance.

### Course model

```python
class Course(BaseModel):
    course_id:         str              # e.g. "2025SP-CS24300"
    course_code:       str              # e.g. "CS 243"
    course_name:       str              # e.g. "Artificial Intelligence Basics"
    semester:          str              # e.g. "Spring 2025"
    credits:           int              # >= 0
    enrollment_status: EnrollmentStatus # enrolled | completed | dropped | waitlisted
```

`EnrollmentStatus` is a `StrEnum` (Python 3.11+), so `EnrollmentStatus.enrolled == "enrolled"` is `True` and JSON serialisation works without a custom encoder.

---

## Architecture

```
AI Client (ChatGPT / MCP-compatible assistant)
        │  MCP protocol (stdio)
        ▼
MCP Server  (server.py)
        │  calls
        ▼
Data Provider  (data_provider.py)
        │  reads & validates
        ▼
fixtures/sample_courses.json  →  list[Course]
        │  .model_dump() + json.dumps()
        ▼
JSON string returned to AI client
```

| Layer | File | Responsibility |
|---|---|---|
| **MCP Server** | `server.py` | Registers tools; serialises `Course` objects at the boundary. |
| **Data Provider** | `data_provider.py` | Loads, validates, and filters course data. Swappable for Brightspace. |
| **Models** | `models.py` | `Course` and `EnrollmentStatus` — validation and serialisation. |
| **Fixture** | `fixtures/sample_courses.json` | Fictional courses for development and testing. |

The data provider is the **only** place that knows where data comes from. When Brightspace integration is ready, only `data_provider.py` changes; `server.py` and the tool signatures stay the same.

### End-to-end data flow example

```
AI client calls get_course_details(course_id="2025SP-CS24300")
  → server.py:get_course_details("2025SP-CS24300")
  → data_provider.get_course_details("2025SP-CS24300")
  → reads fixtures/sample_courses.json
  → parses all records into list[Course] via Pydantic
  → finds course with matching course_id
  → returns Course object
  → server.py calls course.model_dump() → plain dict
  → json.dumps() → JSON string
  → SDK wraps in TextContent / CallToolResult
  → AI client receives {"course_id": "2025SP-CS24300", "course_code": "CS 243", ...}
```

### Sample data vs. Brightspace integration

`fixtures/sample_courses.json` contains **fictional course records** that do not represent any real academic data. This lets the entire server and all tools be built, tested, and demonstrated without a Brightspace connection.

---

## Technology stack

| Tool | Purpose |
|---|---|
| Python 3.11+ | Primary language |
| [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) v2 with `MCPServer` | MCP server framework |
| [Pydantic](https://docs.pydantic.dev/) v2 | Data validation and serialisation |
| [HTTPX](https://www.python-httpx.org/) | Async HTTP client for future Brightspace requests |
| [python-dotenv](https://github.com/theskumar/python-dotenv) | Local environment configuration |
| [pytest](https://pytest.org/) + pytest-asyncio | Testing |
| [Ruff](https://docs.astral.sh/ruff/) | Linting and formatting |

---

## Project structure

```
purdue-assistant/
├── docs/
│   └── brightspace-integration.md   # API research, auth blockers, next steps
├── src/
│   └── purdue_assistant/
│       ├── __init__.py              # Package, __version__
│       ├── server.py                # MCPServer and all tool definitions
│       ├── data_provider.py         # Loads, validates, and filters course data
│       ├── models.py                # Course and EnrollmentStatus (Pydantic)
│       ├── config.py                # Settings loaded from env / .env file
│       ├── brightspace_client.py    # Read-only HTTP client skeleton (no OAuth yet)
│       └── fixtures/
│           └── sample_courses.json  # Fictional sample data
├── tests/
│   ├── test_models.py               # Course model validation and serialisation
│   ├── test_data_provider.py        # Data loading, filtering, and error handling
│   ├── test_server.py               # MCP tool discovery and invocation (all 6 tools)
│   ├── test_config.py               # Settings loading, validation, SecretStr security
│   └── test_brightspace_client.py   # HTTP client with mocked transport
├── .env.example                     # Configuration template (no real credentials)
├── .gitignore
├── pyproject.toml
└── README.md
```

---

## Installation

### Prerequisites

- Python 3.11 or newer
- Git

### Setup

```bash
git clone https://github.com/AgamRandhawa07/Purdue-Assistant.git
cd Purdue-Assistant

python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

pip install -e ".[dev]"

cp .env.example .env
```

### Verify the installation

```bash
python -c "import purdue_assistant; print(purdue_assistant.__version__)"
pytest
```

---

## Running the server

The server communicates over stdio. It is intended to be launched by an MCP client, not run interactively.

```bash
# Via the installed script
purdue-assistant

# Via the Python module
python -m purdue_assistant.server
```

---

## Example tool calls

Using MCP Inspector or any MCP client:

```
get_server_status()
→ {"name": "Purdue Assistant", "version": "0.1.0", "status": "running"}

get_enrolled_courses()
→ [{"course_id": "2025SP-CS24300", "course_code": "CS 243", ...}, ...]

get_course_details(course_id="2025SP-CS24000")
→ {"course_id": "2025SP-CS24000", "course_code": "CS 240",
   "course_name": "Programming in C", "semester": "Spring 2025",
   "credits": 3, "enrollment_status": "enrolled"}

get_course_details(course_id="INVALID-ID")
→ {"error": "No course found with course_id 'INVALID-ID'. Check the ID and try again."}

get_courses_by_semester(semester="Fall 2024")
→ [{"course_code": "CS 250", ...}, {"course_code": "CS 251", ...}]

get_courses_by_semester(semester="summer 1999")
→ []
```

---

## Testing with MCP Inspector

MCP Inspector is an interactive browser-based tool for manually testing MCP servers. Node.js is required.

```bash
source .venv/bin/activate
npx @modelcontextprotocol/inspector purdue-assistant
```

This launches `purdue-assistant` as a child process, communicates over stdio, and opens Inspector in your browser. From there you can list all six tools, call them with custom arguments, and inspect the raw JSON-RPC messages.

---

## Development

```bash
source .venv/bin/activate

# Run all 73 tests
pytest -v

# Lint
ruff check src/ tests/

# Format
ruff format src/ tests/
```

---

## Security notes

This repository will never contain real credentials, API tokens, session cookies, or personal academic data. All sensitive files are excluded by `.gitignore`. The fixture file is fictional and safe to commit.

---

## Brightspace integration status

Direct Brightspace API access requires registering an OAuth 2.0 application through the institution's **Manage Extensibility** admin tool — a permission that individual students do not have. This means app registration requires Purdue IT approval. See [`docs/brightspace-integration.md`](docs/brightspace-integration.md) for a full summary of the research, the relevant API endpoints, and the available paths forward.

The `config.py` module loads Brightspace credentials from `.env` when present, and `brightspace_client.py` provides the HTTP layer needed to call the API once a valid token is available. Neither is wired into any MCP tool yet.

---

## Development status

| Phase | Status |
|---|---|
| **Phase 1 — Initial setup** | ✅ Complete |
| **Phase 2 — MCP server + sample data** | ✅ Complete |
| **Phase 3 — Pydantic models + expanded tools** | ✅ Complete |
| **Phase 4 — Brightspace research + HTTP foundation** | ✅ Complete |
| **Phase 5 — Brightspace integration** | Blocked pending Purdue IT registration |
