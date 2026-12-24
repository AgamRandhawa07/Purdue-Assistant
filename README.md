# Purdue Assistant

A personal academic assistant for Purdue University D2L Brightspace, built with the Model Context Protocol (MCP). It exposes academic tools that allow MCP-compatible AI assistants (such as ChatGPT) to retrieve course information, assignments, grades, and other academic data on your behalf.

This is a personal project and portfolio piece, developed incrementally with a focus on clean architecture and security.

> **Current state:** The server is running and exposes three working tools backed by a local sample data file. It does not connect to Brightspace yet.

---

## Available MCP tools

| Tool | Description |
|---|---|
| `get_server_status` | Returns the application name, version, and running status. Use this to verify connectivity. |
| `echo` | Returns the supplied message unchanged. Use this to verify parameter passing. |
| `get_enrolled_courses` | Returns currently enrolled courses. Currently reads from a local sample JSON fixture — not from Brightspace. |

---

## Architecture

The application is composed of four independent layers:

```
AI Client (ChatGPT / MCP-compatible assistant)
        │  MCP protocol (stdio)
        ▼
MCP Server  ──►  Application Logic  ──►  Data Provider
(server.py)      (future modules)        (data_provider.py)
                                              │
                                              ▼
                                    fixtures/sample_courses.json
                                    (Brightspace API in future)
```

| Layer | File | Responsibility |
|---|---|---|
| **AI Client** | — | Natural language understanding and reasoning (e.g. ChatGPT). |
| **MCP Server** | `server.py` | Registers tools with `MCPServer`; handles the MCP protocol over stdio. |
| **Application Logic** | _(planned)_ | Grade calculation, assignment filtering, validation. |
| **Data Provider** | `data_provider.py` | Loads and filters academic data. Swappable: replace it to use Brightspace without changing the tool signatures. |

### How a tool call flows end-to-end

```
AI client
  → JSON-RPC tools/call (get_enrolled_courses)
  → server.py:get_enrolled_courses()
  → data_provider.get_enrolled_courses()
  → reads fixtures/sample_courses.json
  → filters to enrollment_status == "enrolled"
  → returns list[dict]
  → SDK serialises as TextContent JSON
  → AI client receives course list
```

### Sample data vs. Brightspace integration

The `get_enrolled_courses` tool currently reads from `src/purdue_assistant/fixtures/sample_courses.json`, a file containing **fictional course records** that do not represent any real academic data. This is intentional — it allows the MCP server and all tools to be built, tested, and demonstrated without requiring a live Brightspace connection. When Brightspace integration is ready, only `data_provider.py` will change.

---

## Technology stack

| Tool | Purpose |
|---|---|
| Python 3.11+ | Primary language |
| [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) v2 with `MCPServer` | MCP server framework |
| [Pydantic](https://docs.pydantic.dev/) v2 | Structured data models and validation _(planned)_ |
| [HTTPX](https://www.python-httpx.org/) | Async HTTP client for future Brightspace API requests |
| [python-dotenv](https://github.com/theskumar/python-dotenv) | Local environment configuration |
| [pytest](https://pytest.org/) + pytest-asyncio | Testing |
| [Ruff](https://docs.astral.sh/ruff/) | Linting and formatting |

---

## Project structure

```
purdue-assistant/
├── src/
│   └── purdue_assistant/
│       ├── __init__.py              # Package, __version__
│       ├── server.py                # MCPServer definition and tool registration
│       ├── data_provider.py         # Loads and filters academic data
│       └── fixtures/
│           └── sample_courses.json  # Fictional sample data for development
├── tests/
│   ├── test_server.py               # MCP tool discovery and invocation tests
│   └── test_data_provider.py        # Data loading and filtering tests
├── .env.example                     # Configuration template (no real credentials)
├── .gitignore
├── pyproject.toml                   # Project metadata, dependencies, tool config
└── README.md
```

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

# Install dependencies (includes dev tools)
pip install -e ".[dev]"

# Copy the environment template
cp .env.example .env
# Edit .env to add credentials when they become available
```

### Verify the installation

```bash
# Check the package is importable and returns a version
python -c "import purdue_assistant; print(purdue_assistant.__version__)"

# Run the test suite
pytest
```

---

## Running the server

The server communicates over stdio. It is intended to be launched by an MCP client (such as ChatGPT Desktop or MCP Inspector), not run interactively in a terminal.

**Via the installed script:**
```bash
purdue-assistant
```

**Via the Python module:**
```bash
python -m purdue_assistant.server
```

Both commands start the server and block, reading JSON-RPC messages from stdin and writing responses to stdout. Press `Ctrl+C` to stop.

---

## Testing with MCP Inspector

MCP Inspector is an interactive browser-based tool for manually testing MCP servers. It lets you discover tools, call them with custom arguments, and inspect the raw JSON-RPC messages.

### Install MCP Inspector

MCP Inspector is distributed as an npm package. You need Node.js installed.

```bash
npm install -g @modelcontextprotocol/inspector
```

Or run it without installing:

```bash
npx @modelcontextprotocol/inspector
```

### Launch with the Purdue Assistant server

Activate your virtual environment first, then run:

```bash
source .venv/bin/activate
npx @modelcontextprotocol/inspector purdue-assistant
```

This tells Inspector to launch `purdue-assistant` as a subprocess and communicate with it over stdio. A local web server starts and Inspector opens in your browser.

### Expected results for each tool

| Tool | Arguments | Expected result |
|---|---|---|
| `get_server_status` | _(none)_ | JSON: `{"name": "Purdue Assistant", "version": "0.1.0", "status": "running"}` |
| `echo` | `message`: `"hello"` | `"hello"` |
| `get_enrolled_courses` | _(none)_ | JSON array of 3 courses (CS 243, CS 240, MA 261) with `enrollment_status: "enrolled"` |

---

## Development

Activate the virtual environment before working:

```bash
source .venv/bin/activate
```

**Run tests:**
```bash
pytest -v
```

**Lint:**
```bash
ruff check src/ tests/
```

**Format:**
```bash
ruff format src/ tests/
```

---

## Security notes

This repository will never contain real credentials, API tokens, session cookies, or personal academic data. All sensitive files are excluded by `.gitignore`. Use `.env` for local secrets and ensure it is never committed.

The fixture file `sample_courses.json` contains **fictional data only** and is safe to commit.

---

## Development status

| Phase | Status |
|---|---|
| **Phase 1 — Initial setup** | ✅ Complete |
| **Phase 2 — MCP server + sample data** | ✅ Complete |
| **Phase 3 — Pydantic data models** | Planned |
| **Phase 4 — Application logic** | Planned |
| **Phase 5 — Brightspace integration** | Planned |
