# 🧠 Reva — Your AI Operating System for Life

> A voice-first, memory-first, proactive AI that knows your goals, manages your work, understands what you see, automates your digital life, and eventually lives across your PC, phone, and smart glasses.

## ✨ What Reva Can Do (Phase 1)

- 🎤 **Voice conversations** — talk to Reva naturally with speech-to-text and text-to-speech
- 🧠 **Remembers everything** — short-term, long-term, and semantic memory that persists
- 💬 **Chat via CLI or API** — interactive terminal or REST/WebSocket endpoints
- 🎭 **Personality modes** — Friend, Teacher, Coach, Researcher, Programmer, Business Advisor, Professional
- 🏠 **Runs locally** — your data stays on your machine, powered by Ollama

## 🚀 Quick Start

### Prerequisites

1. **Python 3.11+**
2. **[uv](https://docs.astral.sh/uv/)** — modern Python package manager
3. **[Ollama](https://ollama.ai/)** — local LLM runtime
4. **[ffmpeg](https://ffmpeg.org/)** — required for audio processing
5. **[espeak-ng](https://github.com/espeak-ng/espeak-ng)** — required for Piper TTS

### Setup

```bash
# Clone the repo
git clone https://github.com/aaryansingh1618/Reva.git
cd Reva

# Copy environment config
cp .env.example .env

# Install dependencies
uv sync

# Pull an LLM model
ollama pull qwen2.5:7b
ollama pull nomic-embed-text

# Start Reva server
uv run uvicorn reva.main:app --reload

# Or use the CLI
uv run reva chat
```

### API Docs

Once the server is running, visit: **http://localhost:8000/docs**

## 🏗️ Architecture

```
Reva/
├── src/reva/
│   ├── main.py          # FastAPI application
│   ├── config.py        # Global settings
│   ├── cli.py           # Interactive CLI
│   ├── voice/           # 🎤 Voice Engine (STT + TTS + VAD)
│   ├── brain/           # 🧠 LLM Brain (Ollama + LangChain)
│   ├── memory/          # 💾 Memory Engine (ChromaDB + SQLite)
│   ├── personality/     # 🎭 Personality Modes
│   ├── planner/         # 📋 Planning Engine (Phase 2)
│   ├── automation/      # ⚡ Automation Engine (Phase 2)
│   ├── vision/          # 👁️ Vision Engine (Phase 3)
│   ├── knowledge/       # 📚 Knowledge/RAG (Phase 2)
│   ├── devices/         # 📱 Device Manager (Phase 4)
│   ├── learning/        # 📈 Learning Engine (Phase 5)
│   ├── health/          # ❤️ Health System (Phase 5)
│   └── security/        # 🔒 Security Layer (Phase 5)
├── tests/
├── data/                # Runtime data (gitignored)
└── pyproject.toml
```

## 🛠️ Development

```bash
# Run tests
uv run pytest -v

# Lint & format
uv run ruff check src/
uv run ruff format src/

# Run in debug mode
REVA_DEBUG=true uv run uvicorn reva.main:app --reload
```

## 📍 Roadmap

| Phase | Timeline | Features |
|-------|----------|----------|
| **1** ✅ | Months 1–2 | Voice, Chat, Local LLM, Memory, Personality |
| **2** | Months 2–4 | Browser automation, File management, Planner, Email, Study assistant |
| **3** | Months 4–6 | Vision, OCR, Screen understanding, Coding assistant |
| **4** | Months 6–9 | Android app, Cross-device sync, Cloud sync |
| **5** | Months 9–12 | Desktop control, Multi-agent, Proactive suggestions |
| **6** | Year 1–2 | Smart glasses, Always-on, Wearable support |

---

*Built with ❤️ by Aaryan Singh*
