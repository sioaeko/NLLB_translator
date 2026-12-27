<div align="center">

<img src="frontend/app/icon.svg" width="88" height="88" alt="NLLB Translator" />

# NLLB Translator

**A multi-engine translator across 200 languages — open models on your own server, or cloud models with your own key, all from one clean UI.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-15-000000?logo=nextdotjs&logoColor=white)
![Tailwind](https://img.shields.io/badge/Tailwind-3-06B6D4?logo=tailwindcss&logoColor=white)

</div>

<p align="center">
  <a href="https://huggingface.co/spaces/Asanari/nllb-translator">
    <img src="docs/demo.gif" width="820" alt="NLLB Translator demo — picking an engine and translating" />
  </a>
</p>

<p align="center"><b><a href="https://huggingface.co/spaces/Asanari/nllb-translator">▶ Live demo</a></b></p>

---

Pick the translation **engine per request**: **NLLB-200**, Tencent's **Hy-MT2**, **TranslateGemma 4B**, **Qwen3.5 2B**, and **Qwen3 1.7B** run inside the Space (no third-party API or key needed). TranslateGemma and the two small Qwen models use a bundled Ollama server. Cloud models — **Gemini**, **Qwen** and **GPT-OSS** on Groq, anything on **OpenRouter**, or OpenAI's low-cost **GPT-6 Luna** — work with your own key. A FastAPI backend with a small provider registry does the routing; a Next.js + Tailwind frontend puts it all on one surface.

> This is a v2 rebuild of the original Gradio-based NLLB translator, re-architected into a multi-engine FastAPI + Next.js web app.

## 🔧 Engines

| Engine | Where it runs | Enabled when | Notes |
| --- | --- | --- | --- |
| **NLLB-200 (600M)** | 🖥️ this server | model converted | Meta · 200 languages · int8 CPU inference |
| **Hy-MT2 (1.8B)** | 🖥️ this server | GGUF downloaded | Tencent, 2026 · 38 languages incl. Korean · translation-focused |
| **TranslateGemma 4B** | 🖥️ this Space (Ollama) | bundled model ready | Google, 2026 · 55 languages · slower on free CPU |
| **Qwen3.5 2B** | 🖥️ this Space (Ollama) | bundled model ready | 201 languages and dialects · Q4_K_M, ~1.9 GB · thinking disabled |
| **Qwen3 1.7B** | 🖥️ this Space (Ollama) | bundled model ready | 119 languages and dialects incl. Korean · Q4_K_M, ~1.4 GB · thinking disabled |
| **Gemini 3.5 Flash-Lite** | ☁️ Google | Gemini key | free tier · strong on Korean / CJK |
| **Qwen 3.8 27B** | ☁️ Groq | Groq key | free tier · strong on CJK |
| **GPT-OSS 120B** | ☁️ Groq | Groq key | free tier · very fast |
| **OpenRouter** | ☁️ OpenRouter | OpenRouter key | any model; free Gemma 4 31B by default |
| **GPT-6 Luna** | ☁️ OpenAI | OpenAI key | paid, $0.10 / $0.50 per 1M tokens |

- **Keys** can live on the server (env vars / Space secrets) or be pasted by each visitor in the app's **API keys** panel. Pasted keys stay in that browser and are passed through per request — the server never stores them.
- **Groq retires models often.** If a configured Groq model disappears, the backend looks up Groq's live catalogue and switches to the newest model of the same family.
- **OpenRouter presets** include free Gemma 4 26B A4B, plus Qwen 3.8 Flash, Qwen 3.7 Flash, GLM 5.3 Flash, and DeepSeek V4.1 Flash alongside the existing choices. You can also enter a custom model ID; all OpenRouter models use your OpenRouter key.
- Every engine **reports its own availability**; the UI only offers the ready ones and tells you how to enable the rest. Adding another engine is one file (see [below](#adding-an-engine)).

## ✨ Features

- **Multiple engines, one UI** — switch engines mid-session; local and cloud side by side, grouped.
- **200 languages** — search by English name, FLORES code, Korean, native name or browser language where supported.
- **Compare translations** — after a translation finishes, select **Compare** for another version from a model on this server. Choose a different available local model in the comparison panel. This never starts a second cloud request.
- **Check numbers** — if a digit group from the source occurs fewer times in the output, expand the note to review it. This is a browser-side hint. Numbers written as words or reformatted may be flagged, and matching digits do not guarantee accuracy.
- **No third-party API for local engines** — all five local engines translate on the server; cloud engines are labelled with where the text goes.
- **Built for typing** — translation waits for IME composition to finish. Pasting and examples skip the typing delay. Use Ctrl/⌘ + Enter to translate immediately, Esc in the source box or **Stop** to interrupt, and **Undo clear** to restore the last cleared input. Text beyond the server limit stays editable without sending a truncated request.
- **Progressive output** — LLM translations appear as tokens arrive. NLLB displays the first sentence, then translates the rest in small batches. Changing input or settings cancels the old stream. Interrupted output is labelled and cannot replace the source during a swap.
- **Reuse completed translations** — bounded memory caches on the server for local models and in the browser tab for all engines.
- **Keyboard and screen-reader friendly** — arrow keys / Enter / Esc in every picker, labelled controls, live-region output, correct `lang` / `dir` on text.
- **Deploy free** — single-container HuggingFace Space, or split Vercel + backend. See [DEPLOY.md](DEPLOY.md).

## 🏗️ Architecture

```
┌──────────────┐ HTTP / NDJSON   ┌───────────────────────────────────────────┐
│  Next.js UI  │ ──────────────▶ │  FastAPI  ·  /api/*                       │
│  engine +    │ ◀────────────── │  provider registry                        │
│  lang picker │  (+ user keys)  │   ├─ nllb         🖥️ CTranslate2 int8     │
└──────────────┘                 │   ├─ hymt         🖥️ llama.cpp (GGUF)     │
                                 │   ├─ ollama       🖥️ TranslateGemma      │
                                 │   ├─ ollama_qwen35 🖥️ Qwen3.5 2B        │
                                 │   ├─ ollama_qwen3  🖥️ Qwen3 1.7B        │
                                 │   ├─ gemini       ☁️ Google               │
                                 │   ├─ groq_qwen    ☁️ Groq                 │
                                 │   ├─ groq_gptoss  ☁️ Groq                 │
                                 │   ├─ openrouter   ☁️ OpenRouter           │
                                 │   └─ openai       ☁️ OpenAI               │
                                 └───────────────────────────────────────────┘
```

```
NLLB-Trans/
├── backend/                 FastAPI + provider registry
│   ├── main.py              API: JSON + streaming translation, engines, languages
│   ├── inference_runtime.py CPU quota detection + shared local inference slot
│   ├── providers/           one file per engine + shared chat client
│   ├── languages.py         FLORES-200 code ↔ name mapping
│   ├── convert_model.py     NLLB: HF → CTranslate2 int8
│   ├── fetch_hymt.py        Hy-MT2: download the official GGUF
│   ├── ollama_service.py    Space: prepare Ollama models and supervise services
│   └── requirements-llm.txt llama.cpp bindings for Hy-MT2 (optional)
├── frontend/                Next.js (App Router) + Tailwind CSS
│   ├── app/                 page, layout, favicon
│   ├── components/          Translator · EngineSelect · LanguageSelect · Settings · …
│   └── lib/                 API client, key storage, engine metadata
├── Dockerfile               single-container build (HuggingFace Space)
├── docker-compose.yml       local two-container dev
└── DEPLOY.md                deployment guide
```

## 🚀 Quick start

### Docker Compose (local)

```bash
cp backend/.env.example backend/.env   # optional: add API keys
docker compose up --build
```

Frontend → <http://localhost:3000>, backend → <http://localhost:8000>. The first build downloads and prepares the local models (NLLB ~2.4 GB, Hy-MT2 ~1.1 GB, one time).

### Manual (dev)

**Backend**

```bash
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# NLLB-200 — one-time conversion to CTranslate2 int8 (conversion needs torch;
# runtime inference does not):
pip install -r requirements-convert.txt --extra-index-url https://download.pytorch.org/whl/cpu
python convert_model.py

# Hy-MT2 (optional) — prebuilt llama.cpp CPU wheel + the official GGUF:
pip install -r requirements-llm.txt --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu --only-binary=llama-cpp-python
python fetch_hymt.py

cp .env.example .env          # optional: server-side API keys
uvicorn main:app --reload --port 8000
```

**Frontend**

```bash
cd frontend
npm install
cp .env.local.example .env.local     # points at http://localhost:8000
npm run dev
```

Open <http://localhost:3000>. With no local model and no keys the app still runs and shows how to enable each engine.

## 🔌 Enabling the other engines

```bash
# All three Ollama models are bundled in the Space. For manual dev, install
# and start Ollama, then pull whichever engines you want to enable:
ollama pull translategemma:4b
ollama pull qwen3.5:2b-q4_K_M
ollama pull qwen3:1.7b
# Optional per-engine overrides (the selected tags must already be installed):
export OLLAMA_MODEL=translategemma:4b
export OLLAMA_QWEN35_MODEL=qwen3.5:2b-q4_K_M
export OLLAMA_QWEN3_MODEL=qwen3:1.7b

# Cloud engines — paste keys in the app, or set them server-side:
#   GEMINI_API_KEY      https://aistudio.google.com/apikey   (free tier)
#   GROQ_API_KEY        https://console.groq.com/keys        (free tier)
#   OPENROUTER_API_KEY  https://openrouter.ai/keys           (free + paid models)
#   OPENAI_API_KEY      https://platform.openai.com/api-keys (paid, low cost)
```

## 🧩 API

| Method | Endpoint | Body / Params | Description |
| --- | --- | --- | --- |
| `GET` | `/api/health` | — | Liveness + default engine |
| `GET` | `/api/engines` | — | Availability, setup hints, `supported_languages` when known and `max_input_chars` for this server |
| `GET` | `/api/languages` | — | List of `{ code, name }` |
| `POST` | `/api/translate` | `{ text, source, target, engine? }` | Translate; `engine` selects the engine |
| `POST` | `/api/translate/stream` | same body and headers as `/api/translate` | NDJSON stream: `delta`, then `done` or `error` |

Language codes are FLORES-200 (`<iso639-3>_<script>`), e.g. `eng_Latn`, `kor_Hang`, `jpn_Jpan`. Omit `engine` to use the first available one. Cloud engines accept a per-request key in `X-Gemini-Key`, `X-Groq-Key`, `X-OpenRouter-Key` (plus `X-OpenRouter-Model`) or `X-OpenAI-Key`.

The Ollama engine IDs are `ollama` (TranslateGemma), `ollama_qwen35`, and
`ollama_qwen3`. Each reports availability independently when its model is installed.

```bash
curl -X POST http://localhost:8000/api/translate \
  -H "Content-Type: application/json" \
  -d '{"text":"The weather is lovely today.","source":"eng_Latn","target":"kor_Hang","engine":"hymt"}'
# → {"translation":"오늘 날씨가 아주 좋네요.", ...}
```

The browser uses `/api/translate/stream`. Each newline-delimited JSON object is
either `{"type":"delta","text":"..."}`, a `done` event containing the full
`translation`, language codes and engine, or an `error` event containing `detail`
and `status`. Wait for `done` before treating output as complete; a connection
ending early is an error. The original JSON endpoint remains available.

### Response behavior on free CPU

NLLB keeps beam size 4. It sends the first completed sentence immediately and
groups up to eight subsequent segments for CPU inference. Repeated sentences
and unchanged portions of an edited paragraph can use the cache. Long sentences
are split at clause or word boundaries where possible. If a decoder result lacks
its end token, the server discards it and retries smaller pieces. Very long
Hy-MT2 and Ollama inputs are also split to leave room for generated output.
Splitting can change phrasing or context. Model loading, prompt processing,
text length and concurrent visitors still affect response time.

All local engines share one inference slot in each backend process, so they do
not compete for the Space's two CPUs. The Space image pins `HYMT_THREADS` and
`CT2_THREADS` to 2 as well as Ollama's translation threads. Other installations
can leave the Hy-MT2/NLLB values at 0 to detect CPU affinity and container quotas.

NLLB and Hy-MT2 each retain up to 2,048 completed segments. Each Ollama engine retains
up to 256 completed prompts and results. These caches are in server memory and reset on
restart. The browser retains up to 32 successful results in the current tab's
memory, clears them when key/model settings change, and loses them on reload.
Incomplete or failed results are not added to these caches.

The browser aborts superseded streams immediately. Server work observes
cancellation while waiting for the local inference slot and between generated
chunks. Hy-MT2 can finish its current decoding step first, and NLLB finishes its
active batch. Ollama/cloud HTTP reads can remain blocked until the next event or
read timeout; cancellation does not guarantee immediate upstream termination.

### Adding an engine

Create `backend/providers/<name>.py` implementing `TranslationProvider`
(`is_available()` + `translate()`), then add an instance to the list in
[`backend/providers/__init__.py`](backend/providers/__init__.py). OpenAI-compatible
chat APIs can reuse `providers/chat_api.py`. The engine shows up in the UI
automatically once it's available.
Implement `stream_translate(..., cancel=None)` to yield incremental text and
honor the cancellation event; the base implementation yields the completed
`translate()` result for providers without streaming support.

## ☁️ Deploy

- **HuggingFace Space (single container)** — the root [`Dockerfile`](Dockerfile) builds the static frontend, the API, and all five local models into one image served from one origin. Ollama stays internal to the container, loads one model at a time, and keeps it for up to ten idle minutes to reduce repeated loading. Switching models can still require a reload. The Ollama engines use a 4K context and two CPU threads; Qwen thinking is disabled for translation.
- **Split** — frontend on Vercel + backend on any Docker host. The backend-only image includes NLLB and Hy-MT2; Ollama requires a separate service and model pulls.

Full steps, including Space metadata and secrets, in **[DEPLOY.md](DEPLOY.md)**.

## 🛠️ Tech stack

`FastAPI` · `CTranslate2` (int8) · `llama.cpp` · `transformers` · `Next.js 15` · `React 19` · `Tailwind CSS` · `Docker`

Engines: [NLLB-200](https://huggingface.co/facebook/nllb-200-distilled-600M) · [Hy-MT2](https://huggingface.co/tencent/Hy-MT2-1.8B) · [TranslateGemma](https://ollama.com/library/translategemma) · [Qwen3.5 2B](https://ollama.com/library/qwen3.5:2b-q4_K_M) · [Qwen3 1.7B](https://ollama.com/library/qwen3:1.7b) · [Gemini](https://ai.google.dev) · [Groq](https://groq.com) · [OpenRouter](https://openrouter.ai) · [OpenAI](https://platform.openai.com)

## 📜 License

MIT — see [LICENSE](LICENSE). Model weights and services keep their own terms:
NLLB-200 is [CC-BY-NC 4.0](https://huggingface.co/facebook/nllb-200-distilled-600M),
Hy-MT2 is [Apache-2.0](https://huggingface.co/tencent/Hy-MT2-1.8B), TranslateGemma
follows the Gemma Terms of Use, and the cloud engines are used through their
providers' APIs under their respective terms.
The local [Qwen3.5 2B](https://huggingface.co/Qwen/Qwen3.5-2B) and
[Qwen3 1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) weights are Apache-2.0.
