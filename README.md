# Digital Twin

An AI-powered digital twin chatbot built with **Google ADK (Agent Development Kit)** and **Gradio**, grounded in a personal summary, a CV PDF (`cv.pdf`), and live career facts fetched over **MCP (Model Context Protocol)** from **Reactive Resume**.

Visitors can chat naturally about the owner's career, background, skills, projects, and achievements while the agent stays in character, pulls authoritative up-to-date facts on demand, and avoids fabricating information.

---

## Features

- **Multi-source grounding** — Combines static context (`summary.txt` and `cv.pdf`) with live, structured career facts queried via Reactive Resume's Streamable HTTP MCP server (`api_career_facts`).
- **On-demand recruiter contact info** — Exposes an optional `get_contact_info` ADK tool backed by `CONTACT_EMAIL` and `CONTACT_PHONE` environment variables, keeping personal contact details out of Git and sharing them only when a visitor explicitly asks how to get in touch.
- **Flexible LLM backends** — Works natively with **Google Gemini** or with **OpenAI** (and other LiteLLM-supported providers) via Google ADK's `LiteLlm` adapter.
- **Per-visitor session isolation** — Tracks each browser visitor with an isolated Google ADK session (`InMemorySessionService`), rotates sessions on new conversations, and caps tracked sessions (`1000` LRU) to bound memory usage.
- **Multiple run modes** — Run as a production-ready **Gradio** web app (`app.py`), or inspect and debug directly with the **Google ADK Dev UI** (`adk web`) and **ADK CLI** (`adk run`).
- **Graceful MCP fallback** — If Reactive Resume MCP credentials or URL are omitted, the agent starts cleanly using `summary.txt` and `cv.pdf` alone.
- **Render-ready deployment** — Includes a `render.yaml` Blueprint with automatic host/port binding, health checks, and production error masking.

---

## Architecture

```mermaid
flowchart LR
    Visitor["Website Visitor"] -->|Chat| Gradio["Gradio Web UI (app.py)"]
    Gradio -->|Per-visitor session| Runner["Google ADK Runner (InMemorySessionService)"]
    Runner --> Agent["root_agent (digital_twin/agent.py)"]

    Agent --> LLM["LLM Provider (Gemini Native or OpenAI via LiteLLM)"]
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
5. `app.py` exposes `DigitalTwinChatApp`, wrapping `gr.ChatInterface` around ADK's `Runner` with per-visitor sessions keyed by Gradio's `request.session_hash`.

---

## Project Structure

```text
.
├── app.py                  # Render-ready Gradio web application entrypoint
├── digital_twin/
│   ├── __init__.py         # Exports root_agent, create_digital_twin_agent, WELCOME_MESSAGE
│   └── agent.py            # Google ADK agent definition, model resolution & MCP toolset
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
- An API key for **OpenAI** or **Google Gemini**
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

At minimum, configure **one LLM provider** (`OPENAI_API_KEY` or `GOOGLE_API_KEY`). To enable live career facts, also set `REACTIVE_RESUME_API_KEY` and `REACTIVE_RESUME_MCP_URL` (see [Configuration](#configuration)).

### 4. Run the application

Choose whichever interface fits your workflow:

| Mode | Command | Notes |
| --- | --- | --- |
| **Gradio Web UI** | `python app.py` | Starts on `http://localhost:7860` and opens your browser automatically |
| **Google ADK Dev UI** | `python -m google.adk.cli web` | Interactive ADK debugger with event/tool-call inspection |
| **Google ADK CLI** | `python -m google.adk.cli run digital_twin` | Terminal chat session against `digital_twin.root_agent` |

---

## Configuration

All settings are read from environment variables (or `.env` locally; existing shell/host variables take precedence).

### LLM Provider

| Variable | Default | Description |
| --- | --- | --- |
| `AGENT_MODEL` | *(unset)* | Explicit model override (highest priority). Use a bare Gemini name (e.g. `gemini-2.5-flash`) for native ADK Gemini, `provider/model` for any LiteLLM provider, or a bare model name to route through `openai/<model>`. |
| `GOOGLE_API_KEY` / `GEMINI_API_KEY` | *(unset)* | Enables native Google Gemini in ADK (`gemini-2.5-flash` unless overridden by `AGENT_MODEL`). |
| `OPENAI_API_KEY` | *(unset)* | Enables OpenAI via LiteLLM when `AGENT_MODEL` and Gemini keys are not set. |
| `OPENAI_MODEL` | `gpt-5.4-mini` | OpenAI model used with `OPENAI_API_KEY` (auto-prefixed with `openai/` if no provider prefix is supplied). |

**Model resolution order** (`resolve_model()` in `digital_twin/agent.py`):
1. `AGENT_MODEL` (if set)
2. `GOOGLE_API_KEY` or `GEMINI_API_KEY` → `gemini-2.5-flash`
3. `OPENAI_API_KEY` → `openai/<OPENAI_MODEL>` (defaults to `openai/gpt-5.4-mini`)
4. Fallback → `gemini-2.5-flash`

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
| `PORT` | *(unset)* | HTTP port (injected automatically by Render; takes precedence over `GRADIO_SERVER_PORT`). |
| `GRADIO_SERVER_PORT` | `7860` | Fallback server port when `PORT` is unset. |
| `GRADIO_SERVER_NAME` | `0.0.0.0` | Network interface to bind. |
| `OPEN_BROWSER` | `true` | Automatically opens the browser on local launch. Always disabled when `RENDER=true`. |
| `RENDER` | *(unset)* | Set to `true` automatically by Render; disables browser auto-launch and hides detailed Gradio error traces. |

---

## Customizing for Your Own Profile

To adapt this project into your own digital twin:

1. **Personal summary** — Replace the contents of `summary.txt` with your own short biography.
2. **CV / Resume** — Export a redacted copy of your CV or LinkedIn profile (without private contact info) and replace `cv.pdf`.
3. **Branding & greeting** — Update:
   - `WELCOME_MESSAGE` in `digital_twin/agent.py`
   - `title` and `description` in `DigitalTwinChatApp.create_interface()` in `app.py`
4. **Direct contact details** — Set `CONTACT_EMAIL` and `CONTACT_PHONE` in `.env` (and in Render's dashboard when deploying) so the agent can share them on request.
5. **Live career facts** — Connect your own Reactive Resume account via `REACTIVE_RESUME_MCP_URL` and `REACTIVE_RESUME_API_KEY`, or leave them unset to rely purely on `summary.txt` and `cv.pdf`.

---

## Deploying on Render

### Option 1: Render Blueprint (Recommended)

1. Push this repository to GitHub or GitLab (`.env` is gitignored so local secrets are never committed).
2. In the [Render Dashboard](https://dashboard.render.com), select **New → Blueprint** and connect your repository.
3. Render reads `render.yaml` automatically and prompts you for the unsynced secret variables:
   - `OPENAI_API_KEY`
   - `REACTIVE_RESUME_API_KEY`
   - `CONTACT_EMAIL` *(optional)*
   - `CONTACT_PHONE` *(optional)*
   *(To deploy with Google Gemini instead, uncomment `GOOGLE_API_KEY` and `AGENT_MODEL` in `render.yaml` and remove or comment out the OpenAI variables.)*
4. Click **Apply** to build and deploy.

### Option 2: Manual Web Service

1. In the Render Dashboard, select **New → Web Service** and connect your repository.
2. Configure the service:
   - **Runtime:** Python 3 (`3.12.6`)
   - **Build Command:** `pip install --upgrade pip && pip install -r requirements.txt`
   - **Start Command:** `python app.py`
   - **Health Check Path:** `/`
3. Add your environment variables under **Environment** (using `.env.example` as a reference).
4. Deploy — Render automatically sets `PORT` and `RENDER=true`, and `app.py` binds to `0.0.0.0:$PORT` with browser auto-launch and stack-trace exposure disabled.

---

## Security & Operational Notes

- **Keep secrets out of Git** — `.env`, `.env.local`, and `.env.*.local` are listed in `.gitignore`.
- **Least-privilege MCP access** — Always provision a **read-only** Reactive Resume API key. The agent additionally restricts available MCP tools via `tool_filter=["api_career_facts"]`.
- **In-memory sessions** — Conversation history is stored in process memory (`InMemorySessionService`) and resets on server restart or Render free-tier spin-down.
