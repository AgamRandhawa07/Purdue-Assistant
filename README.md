# Purdue Assistant

A personal academic assistant for Purdue University D2L Brightspace, built with the Model Context Protocol (MCP). It exposes academic tools that allow MCP-compatible AI assistants (such as ChatGPT) to retrieve course information, assignments, grades, and other academic data on your behalf.

This is a personal project and portfolio piece, developed incrementally with a focus on clean architecture and security.

---

## Planned capabilities

- Retrieve enrolled courses.
- View upcoming assignments and deadlines.
- Identify missing or unsubmitted assignments.
- Retrieve grades and calculate current course standing.
- Calculate the score needed on a remaining assessment to reach a target grade.
- Retrieve course announcements and materials.
- Support academic planning and study preparation.

---

## Architecture

The application is composed of four independent layers:

```
AI Client (ChatGPT / MCP-compatible assistant)
        │  MCP protocol
        ▼
MCP Server  ──►  Application Logic  ──►  Data Provider
                 (grade calculations,     (Brightspace API /
                  filtering, validation)   alternative source)
```

| Layer | Responsibility |
|---|---|
| **AI Client** | Natural language understanding and reasoning (e.g. ChatGPT). |
| **MCP Server** | Exposes academic tools through the Model Context Protocol. |
| **Application Logic** | Pure Python functions: grade calculation, filtering, validation. Fully testable without a live Brightspace connection. |
| **Data Provider** | Retrieves academic data from Brightspace or a test fixture. Swappable so the rest of the codebase is not affected. |

The data provider is intentionally separate from the MCP tool definitions. This means tools and logic can be developed and tested without a live Brightspace connection. Brightspace authentication and API access will be investigated in a later phase.

---

## Technology stack

| Tool | Purpose |
|---|---|
| Python 3.11+ | Primary language |
| [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) with FastMCP | MCP server framework |
| [Pydantic](https://docs.pydantic.dev/) v2 | Structured data models and validation |
| [HTTPX](https://www.python-httpx.org/) | Async HTTP client for future Brightspace API requests |
| [python-dotenv](https://github.com/theskumar/python-dotenv) | Local environment configuration |
| [pytest](https://pytest.org/) + pytest-asyncio | Testing |
| [Ruff](https://docs.astral.sh/ruff/) | Linting and formatting |

---

## Project structure

```
purdue-assistant/
├── src/
│   └── purdue_assistant/   # Main Python package
│       └── __init__.py
├── tests/                  # Test suite
├── .env.example            # Configuration template (no real credentials)
├── .gitignore
├── pyproject.toml          # Project metadata, dependencies, tool config
└── README.md
```

Additional modules (`server`, `tools`, `models`, `providers`) will be added as development progresses.

---

## Installation

### Prerequisites

- Python 3.11 or newer
- Git

### Setup

```bash
# Clone the repository
git clone https://github.com/AgamRandhawa07/Purdue-Assistant.git
cd Purdue-Assistant

# Create a virtual environment
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# Install dependencies
pip install -e ".[dev]"

# Copy the environment template
cp .env.example .env
# Edit .env to add credentials when they become available
```

### Verify the installation

```bash
# Check the package is importable
python -c "import purdue_assistant; print(purdue_assistant.__version__)"

# Run the test suite
pytest
```

---

## Development

Activate the virtual environment before working:

```bash
source .venv/bin/activate
```

Format and lint:

```bash
ruff format src/ tests/
ruff check src/ tests/
```

---

## Security notes

This repository will never contain real credentials, API tokens, session cookies, or personal academic data. All sensitive files are excluded by `.gitignore`. Use `.env` for local secrets and ensure it is never committed.

---

## Status

**Phase 1 — Initial setup** ✅  
Project structure, dependencies, and tooling configured.

**Phase 2 — Data models** _(planned)_  
Pydantic models for courses, assignments, and grades.

**Phase 3 — Application logic** _(planned)_  
Grade calculation, assignment filtering, and validation functions.

**Phase 4 — MCP server** _(planned)_  
FastMCP server exposing academic tools.

**Phase 5 — Brightspace integration** _(planned)_  
Authorized API or browser-based data provider.
