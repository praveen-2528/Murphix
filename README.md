<p align="center">
  <img src="https://img.shields.io/badge/100%25-local-success?style=for-the-badge" alt="100% Local"/>
  <img src="https://img.shields.io/badge/agentic-core-blueviolet?style=for-the-badge" alt="Agentic Core"/>
  <img src="https://img.shields.io/badge/73-tools-blue?style=for-the-badge" alt="73 Tools"/>
</p>

# Murphix

### *A fully-local, agentic AI that runs your PC — you just talk to it.*

> *"Just tell me what you need."*

No cloud. No APIs. No data leaving your machine. Murphix is a **recursive agent**: it thinks, calls tools, observes results, adapts, and keeps working until your task is done — all powered by a local model through [Ollama](https://ollama.com).

```
"read my polity pdf and summarize it in simple words"
"remember that my name is Praveen"
"create a pdf named report with my study plan"
"extract pages 3-5 from my SSC pdf"
"close Chrome, take a screenshot, and set an alarm for 6 AM"
```

One sentence at a time. Murphix figures out the steps.

---

## How It Works

```
┌──────────────┐   chat    ┌───────────────┐   tools   ┌─────────────┐
│  Chat-first  │ ────────▶ │  Agent core   │ ────────▶ │  73 local   │
│  React UI    │ ◀──────── │  (agent.py)   │ ◀──────── │  functions  │
└──────────────┘  stream   └───────────────┘  results  └─────────────┘
        FastAPI + Ollama (gemma3) — everything on 127.0.0.1
```

The agent loop: **think → act (one tool) → observe → adapt → … → answer**.
It chains tools (search → read → write → verify), recovers from errors by
trying different approaches, asks you questions when a request is ambiguous,
and streams every thought and tool call into the chat as it works.

### Tech Stack & Architecture Highlights

| Layer | Technologies & Implementation |
| :--- | :--- |
| **Agent Core & LLM** | Python, recursive reasoning loop (`agent.py`), local Ollama (`gemma3`) pinned to `127.0.0.1` |
| **Backend & Streaming** | FastAPI, Uvicorn, WebSockets, Pydantic, dynamic plugin loader (`module_loader.py`) |
| **Desktop & Web UI** | React 19, TypeScript, Tailwind CSS, Tauri 2.0, Three.js, Framer Motion |
| **Documents & OS Tools** | `PyMuPDF`, `python-docx`, `openpyxl`, `python-pptx`, `psutil`, `pycaw`, `PyQt6` |
| **Reliability & QA** | LLM JSON auto-repair (`ai_interface.py`), input signature coercion, 20-case `run_checks.py` suite |

---

## What Murphix Can Do (73 tools)

| Category | Highlights |
|----------|------------|
| 📁 **Files** | smart open ("the file with vocabulary words"), create/read/write/append, fuzzy name resolution, zip/unzip, collision-safe writes, folders |
| 📄 **Documents** | read PDF/DOCX/PPTX/XLSX, create PDFs, txt→pdf, word→pdf, merge, extract pages, pdf→word |
| 🧠 **Memory** | long-term facts that survive restarts — *"remember my name is Praveen"* |
| ✅ **Productivity** | to-do list, alarms with a real time parser |
| 🖥️ **System** | volume/brightness/mute, open/close apps, processes, screenshots, wallpaper, battery, storage, recycle bin, lock/sleep/restart |
| 🌐 **Web** | research, latest news, fact-check, download files, read webpages |
| 📋 **Clipboard** | copy/paste |

**Reliability built in:** malformed LLM JSON gets auto-repaired (unclosed
braces, trailing commas, mismatched closers), tool inputs are auto-coerced to
function signatures, destructive actions refuse vague targets, and device
facts (battery/storage) are read from real hardware — never guessed.

---

## The Chat-First UI

One conversation view. No dashboard clutter. Agent activity renders **inline
in the chat** — thoughts as quiet italic lines, tool calls as chips — so you
always see what it's doing. Chat history persists across restarts.

---

## 🚀 Getting Started

### Prerequisites
- **Python 3.10+**
- **[Ollama](https://ollama.com)** with a model: `ollama pull gemma3`
- Node.js 18+ (only if you want to modify the UI — a built copy is served automatically)

### Run

```bash
git clone https://github.com/praveen-2528/Murphix.git
cd Murphix

pip install -r requirements.txt
python api_server.py
```

Open **http://127.0.0.1:8765** — that's the whole app.

### Verify your install

```bash
python run_checks.py
```

20 regression checks covering the JSON repair engine, input coercion, file
operations, fuzzy resolution, and the selection system.

---

## Project Structure

```
Murphix/
├── agent.py               # Recursive agent loop (the brain)
├── api_server.py          # FastAPI backend + serves the UI
├── ai_interface.py        # LLM calls + JSON auto-repair
├── prompt_template.txt    # Task-parsing prompt (ACT / ASK / CHAT)
├── module_loader.py       # Auto-loads every public function as a tool
├── modules/               # Tool modules (drop a .py here = new tools)
│   ├── file_management.py # 26 file tools
│   ├── file_conversion.py # PDF suite
│   ├── productivity.py    # memory, todos, alarms
│   ├── window_app_control.py
│   ├── internet_research.py
│   └── ...
├── file_indexer.py        # Background document indexer + ranked search
├── run_checks.py          # Regression suite
└── murphix-ui/            # React chat interface (built copy served by API)
```

### Adding your own tools

Create a `.py` file in `modules/`, write public functions, add an entry to
`functions.json`:

```python
# modules/my_tools.py
def get_weather_spoiler(city):
    """Returns a fake weather report (add your own logic)."""
    return f"{city}: 24°C, sunny"
```

Restart — Murphix discovers it and the agent can use it. That's the plugin system.

---

## Privacy

**Everything runs on your machine.** Conversations stay in `chat_sessions.json`,
memories in `murphix_data/`, and the file index never leaves your disk. The
only network traffic is web research you explicitly ask for.

---

## Roadmap

| Feature | Status |
|---------|--------|
| Agentic core + 73 tools | ✅ Shipped |
| Chat-first UI + inline agent activity | ✅ Shipped |
| Long-term memory / todos / alarms | ✅ Shipped |
| PDF suite | ✅ Shipped |
| Voice input (offline Whisper) | 🔜 |
| Proactive briefings & reminders UI | 🔜 |
| Desktop packaging (Tauri + tray) | 🔜 |
| Plugin marketplace | 🔜 |

---

## 🤝 Contributing

Issues and PRs welcome — `run_checks.py` must stay green.

## 📜 License

MIT

---

<p align="center">
  <b>Your assistant. Your machine. Your privacy.</b><br/>
  <i>Star ⭐ the repo to follow the journey.</i>
</p>
