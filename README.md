# Digital Twin

An AI-powered digital twin chatbot built with **Google ADK (Agent Development Kit)**, **Google Gemini**, and **FastAPI**, grounded in a personal summary, a redacted CV PDF (`cv.pdf`), and live career facts fetched over **MCP (Model Context Protocol)** from **Reactive Resume**.

Visitors can chat naturally about the owner's career, background, skills, projects, and achievements while the agent stays in character, pulls authoritative up-to-date facts on demand, and avoids fabricating information.

---

## Features

- **Multi-source grounding** — Combines static context (`summary.txt` and `cv.pdf`) with live, structured career facts queried via Reactive Resume's Streamable HTTP MCP server (`api_career_facts`).
- **Native Google Gemini** — Connects directly to Google Gemini via Google ADK (`gemini-2.5-flash` by default, configurable via `AGENT_MODEL`).
- **Lightweight FastAPI chat UI** — Serves a responsive, zero-dependency HTML/CSS/JS chat interface (`static/index.html`) using the `fastapi` and `uvicorn` already bundled by `google-adk`, keeping memory usage well within Render's 512 MB free tier (~160 MB RSS).
- **On-demand recruiter contact info** — Exposes an optional `get_contact_info` ADK tool backed by `CONTACT_EMAIL` and `CONTACT_PHONE` environment variables, keeping personal contact details out of Git and sharing them only when a visitor explicitly asks how to get in touch.
- **Per-visitor session isolation & cleanup** — Tracks each visitor with an isolated Google ADK session (`InMemorySessionService`), serializes concurrent turns per session, supports instant session resets, and deletes evicted LRU sessions (`100` max) to keep RAM bounded.
- **Multiple run modes** — Run as a production-ready **FastAPI** web app (`app.py`), or inspect and debug directly with the **Google ADK Dev UI** (`adk web`) and **ADK CLI** (`adk run`).
- **Graceful MCP fallback** — If Reactive Resume MCP credentials or URL are omitted, the agent starts cleanly using `summary.txt` and `cv.pdf` alone.
- **Render-ready deployment** — Includes a `render.yaml` Blueprint with `/health` checks, `MALLOC_ARENA_MAX=2` container memory tuning, automatic host/port binding, and production error masking.

---

## Architecture

```mermaid
flowchart LR
    Visitor["Website Visitor"] -->|HTTPS| UI["Single-Page Chat UI (static/index.html)"]
    UI -->|POST /api/chat| API["FastAPI Server (app.py)"]
    API -->|Per-visitor session| Runner["Google ADK Runner (InMemorySessionService)"]
    Runner --> Agent["root_agent (digital_twin/agent.py)"]

    Agent -->|Native ADK| Gemini["Google Gemini API"]
    Agent -->|Loaded at startup| Summary["summary.txt"]
    Agent -->|Extracted via pypdf| CV["cv.pdf"]
    Agent -->|On-demand tool| Contact["get_contact_info (CONTACT_EMAIL / CONTACT_PHONE)"]
    Agent -->|Streamable HTTP MCP| MCP["Reactive Resume MCP (api_career_facts)"]
```

### How it works

1. At startup, `digital_twin/agent.py` loads `.env` (without overriding existing platform environment variables), reads `summary.txt`, extracts text from `cv.pdf` with `pypdf`, and builds the agent system prompt.
2. When `REACTIVE_RESUME_MCP_URL` and an API key (or bearer token) are configured, the agent attaches an ADK `McpToolset` using `StreamableHTTPConnectionParams`, restricted to the `api_career_facts` tool with a 5-minute tool-list cache (`300s`).
3. When `CONTACT_EMAIL` or `CONTACT_PHONE` is configured, the agent attaches the `get_contact_info` tool so it can share direct contact details only when a recruiter or visitor explicitly asks.
4. During a conversation, the agent fetches active career facts (`{"all": true}`), treats `status: "active"` facts as authoritative, and ignores `status: "excluded"` entries.
5. `app.py` serves `static/index.html` and exposes lightweight JSON endpoints (`/api/config`, `/api/chat`, `/api/session/reset`, `/health`) backed by `DigitalTwinChatService` and ADK's `Runner`.

---

## Project Structure

```text
.
├── app.py                  # Render-ready FastAPI web application entrypoint
├── static/
│   └── index.html          # Zero-dependency responsive chat frontend
├── digital_twin/
│   ├── __init__.py         # Exports root_agent, create_digital_twin_agent, WELCOME_MESSAGE
│   └── agent.py            # Google ADK agent definition (Gemini) & MCP/contact tools
├── cv.pdf                  # Redacted CV / resume PDF (no private contact details)
├── summary.txt             # Short personal introduction and bio
├── requirements.txt        # Python dependencies
├── render.yaml             # Render Blueprint infrastructure config
├── .env.example            # Environment variable template
└── .gitignore
```

---

## Prerequisites

- **Python 3.12+** (Render Blueprint pins `3.12.6`)
- A **Google Gemini API key** (`GOOGLE_API_KEY`, from [Google AI Studio](https://aistudio.google.com/apikey))
- *(Optional)* A **Reactive Resume** account (hosted at `rxresu.me` or self-hosted) with a **read-only** API key for live career facts

---

## Local Development

### 1. Clone the repository & create a virtual environment

```bash
git clone https://github.com/seriously24/digital-twin.git
cd digital-twin
python -m venv .venv
```

Activate the virtual environment:

- **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  ```
- **Windows (PowerShell):**
  ```powershell
  .\.venv\Scripts\Activate.ps1
  ```

### 2. Install dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Configure environment variables

Copy `.env.example` to `.env` and fill in your credentials:

- **macOS / Linux:** `cp .env.example .env`
- **Windows (PowerShell):** `Copy-Item .env.example .env`

At minimum, set `GOOGLE_API_KEY`. To enable live career facts and recruiter contact sharing, also set `REACTIVE_RESUME_API_KEY`, `REACTIVE_RESUME_MCP_URL`, `CONTACT_EMAIL`, and `CONTACT_PHONE` (see [Configuration](#configuration)).

### 4. Run the application

Choose whichever interface fits your workflow:

| Mode | Command | Notes |
| --- | --- | --- |
| **FastAPI Web UI** | `python app.py` | Starts on `http://127.0.0.1:7860` and opens your browser automatically |
| **Uvicorn (dev reload)** | `uvicorn app:app --reload --port 7860` | Auto-reloads on code changes |
| **Google ADK Dev UI** | `python -m google.adk.cli web` | Interactive ADK debugger with event/tool-call inspection |
| **Google ADK CLI** | `python -m google.adk.cli run digital_twin` | Terminal chat session against `digital_twin.root_agent` |

---

## Configuration

All settings are read from environment variables (or `.env` locally; existing shell/host variables take precedence).

### Google Gemini

| Variable | Default | Description |
| --- | --- | --- |
| `GOOGLE_API_KEY` | *(required)* | API key for Google Gemini (used natively by Google ADK). |
| `AGENT_MODEL` | `gemini-2.5-flash` | Gemini model ID (e.g. `gemini-2.5-flash`, `gemini-2.5-pro`). |

### Reactive Resume MCP *(Optional)*

| Variable | Default | Description |
| --- | --- | --- |
| `REACTIVE_RESUME_MCP_URL` | *(unset)* | Streamable HTTP MCP endpoint (e.g. `https://rxresu.me/mcp` or your self-hosted instance URL). |
| `REACTIVE_RESUME_API_KEY` | *(unset)* | Read-only API key sent via the `x-api-key` header. Create one in Reactive Resume under **Settings → Developer → API Keys**. |
| `REACTIVE_RESUME_BEARER_TOKEN` | *(unset)* | Alternative auth token sent as `Authorization: Bearer <token>` if `REACTIVE_RESUME_API_KEY` is not set. |

> If either `REACTIVE_RESUME_MCP_URL` or both auth variables are unset, the agent logs a warning and runs without MCP tools.

### Direct Contact Information *(Optional)*

| Variable | Default | Description |
| --- | --- | --- |
| `CONTACT_EMAIL` | *(unset)* | Direct email address returned by `get_contact_info` when a recruiter or visitor asks how to get in touch. |
| `CONTACT_PHONE` | *(unset)* | Direct phone number returned by `get_contact_info` when a recruiter or visitor asks how to get in touch. |

> Keeping contact details in environment variables (`.env` locally, Render's Environment settings in production) keeps them out of your Git repository and prevents the bot from volunteering them unprompted.

### Web Server & Runtime (`app.py`)

| Variable | Default | Description |
| --- | --- | --- |
| `PORT` | `7860` | HTTP port (injected automatically by Render). |
| `HOST` | `0.0.0.0` | Network interface to bind. |
| `OPEN_BROWSER` | `true` | Automatically opens the browser on local launch. Always disabled when `RENDER=true`. |
| `RENDER` | *(unset)* | Set to `true` automatically by Render; disables browser auto-launch and hides detailed error traces. |
| `MALLOC_ARENA_MAX` | *(unset locally; `2` on Render)* | Limits glibc memory arenas in Linux containers to keep RSS low. |

---

## Customizing for Your Own Profile

To adapt this project into your own digital twin:

1. **Personal summary** — Replace the contents of `summary.txt` with your own short biography.
2. **CV / Resume** — Export a redacted copy of your CV or LinkedIn profile (without private contact info) and replace `cv.pdf`.
3. **Branding & greeting** — Update:
   - `WELCOME_MESSAGE` in `digital_twin/agent.py`
   - `APP_TITLE` and `APP_DESCRIPTION` in `app.py`
   - Avatar initials and suggested prompt chips in `static/index.html`
4. **Direct contact details** — Set `CONTACT_EMAIL` and `CONTACT_PHONE` in `.env` (and in Render's dashboard when deploying) so the agent can share them on request.
5. **Live career facts** — Connect your own Reactive Resume account via `REACTIVE_RESUME_MCP_URL` and `REACTIVE_RESUME_API_KEY`, or leave them unset to rely purely on `summary.txt` and `cv.pdf`.

---

## Deploying on Render

### Option 1: Render Blueprint (Recommended)

1. Push this repository to GitHub or GitLab (`.env` is gitignored so local secrets are never committed).
2. In the [Render Dashboard](https://dashboard.render.com), select **New → Blueprint** and connect your repository.
3. Render reads `render.yaml` automatically and prompts you for the unsynced secret variables:
   - `GOOGLE_API_KEY`
   - `REACTIVE_RESUME_API_KEY` *(optional)*
   - `CONTACT_EMAIL` *(optional)*
   - `CONTACT_PHONE` *(optional)*
4. Click **Apply** to build and deploy.

### Option 2: Manual Web Service

1. In the Render Dashboard, select **New → Web Service** and connect your repository.
2. Configure the service:
   - **Runtime:** Python 3 (`3.12.6`)
   - **Build Command:** `pip install --upgrade pip && pip install -r requirements.txt`
   - **Start Command:** `python app.py`
   - **Health Check Path:** `/health`
3. Add your environment variables under **Environment** (using `.env.example` as a reference, plus `MALLOC_ARENA_MAX=2`).
4. Deploy — Render automatically sets `PORT` and `RENDER=true`, and `app.py` binds to `0.0.0.0:$PORT` with browser auto-launch and stack-trace exposure disabled.

---

## Security & Operational Notes

- **Keep secrets out of Git** — `.env`, `.env.local`, and `.env.*.local` are listed in `.gitignore`.
- **Least-privilege MCP access** — Always provision a **read-only** Reactive Resume API key. The agent additionally restricts available MCP tools via `tool_filter=["api_career_facts"]`.
- **In-memory sessions** — Conversation history is stored in process memory (`InMemorySessionService`, capped at 100 active sessions with LRU eviction) and resets on server restart or Render free-tier spin-down.
