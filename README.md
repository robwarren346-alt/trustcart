# 🛒 TrustCart AI Service

AI-powered backend for detecting fake product reviews using Ollama, Crawl4AI, and secure FastAPI patterns.

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Ollama installed and running (required) - [Get it here](https://ollama.com)
- Upstash Redis URL (optional for caching)

### Installation
1. **Clone and enter the service directory**
   ```bash
   cd ai_service
   ```
2. **Create and activate a virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # Windows: venv\Scripts\activate
   ```
3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```
4. **Install and start Ollama**
   ```bash
   # Install from https://ollama.com
   # Start Ollama service
   ollama serve
   # Pull a model (in another terminal)
   ollama pull llama3.2
   ```
5. **Configure environment**
   ```bash
   cp ENV_TEMPLATE.txt .env
   # edit .env if you need custom Ollama settings (default is localhost:11434)
   ```
6. **Run the service**
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

API docs are available at `http://localhost:8000/docs` (debug mode only).

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST   | `/api/analyze` | Scrape & analyze reviews for a product URL |
| GET    | `/api/history` | Read cached analysis history (local file) |
| GET    | `/api/health`  | Health status & version info |

## 🧠 How It Works
1. Validate the incoming product URL (with SSRF protection)
2. Check Redis cache (if configured) for existing analysis
3. Scrape public reviews with Crawl4AI (respectful auto-scrolling)
4. Send batches of reviews to Ollama for trust scoring (runs locally!)
5. Summarize results, cache them, and persist to a local JSON store

## 🏗️ Project Structure
```
ai_service/
├── app/
│   ├── main.py              # FastAPI application & middleware
│   ├── models/              # Pydantic schemas & validators
│   ├── routes/              # API routes (analyze, history, health)
│   ├── services/
│   │   ├── ai_analyzer.py   # Ollama integration
│   │   ├── cache.py         # Redis caching wrappers
│   │   ├── scraper.py       # Crawl4AI scraping logic
│   │   └── storage.py       # File-based history persistence
│   └── utils/
│       ├── config.py        # Settings and security defaults
│       └── logger.py        # Structured logging
├── ENV_TEMPLATE.txt         # .env template
├── requirements.txt         # Dependency list
├── README.md                # This document
├── SETUP.md                 # Quick setup guide
└── DEPLOYMENT.md            # Deployment instructions
```

## ⚙️ Configuration

### Required
| Variable | Description |
|----------|-------------|
| `OLLAMA_HOST` | Ollama server URL | `http://localhost:11434` |
| `OLLAMA_MODEL` | Ollama model to use | `llama3.2` |

### Optional
| Variable | Description | Default |
|----------|-------------|---------|
| `OLLAMA_FALLBACK_MODEL` | Fallback model if primary fails | `llama3.2` |
| `REDIS_URL` | Redis connection string | — |
| `REDIS_PASSWORD` | Redis password (if separate) | — |
| `DATA_DIR` | Directory for storing history JSON | `data` |
| `HISTORY_FILENAME` | History file name | `history.json` |
| `HISTORY_MAX_ENTRIES` | Max entries persisted | `200` |
| `MAX_REVIEWS_DEFAULT` | Default review limit | `50` |
| `CACHE_TTL_SECONDS` | Redis cache TTL | `3600` |
| `ANALYSIS_TIMEOUT_SECONDS` | Scrape/analysis timeout | `120` |
| `DEBUG` | Enable docs & verbose logging | `false` |

### Security Defaults
- Only `http`/`https` URLs are accepted
- Private/internal IPs are blocked to mitigate SSRF
- Secure HTTP headers added via `secure` middleware

## 🗂️ Storage
Analysis history is stored locally (no external database). Entries are saved to `DATA_DIR/HISTORY_FILENAME` as JSON; you can back up or rotate this file as needed. Redis caching remains optional.

## 🔐 Security Improvements
- ✅ Environment keys no longer include database credentials
- ✅ SSRF guarding on incoming URLs
- ✅ Security headers (`HSTS`, `CSP`, `X-Frame-Options`, etc.)
- ✅ Docker image hardening (see `Dockerfile`)
- ✅ Dependencies pinned to supported, vulnerability-scanned versions

## 🧪 Testing
```bash
pip install pytest pytest-asyncio httpx
pytest
```

## 🚀 Deployment
- See `DEPLOYMENT.md` for Render, Fly.io, Docker Compose, and CI/CD examples
- Use the provided Dockerfile for container images (`python:3.11-slim-bullseye` base)
- Remember to ensure Ollama is accessible and `OLLAMA_HOST` is configured correctly

## 🆘 Troubleshooting
| Issue | Fix |
|-------|-----|
| 503 AI analyzer unavailable | Ensure Ollama is running: `ollama serve` |
| Model not found | Pull the model: `ollama pull llama3.2` |
| Scraper finds no reviews | Check URL validity & ensure page allows scraping |
| Cache warnings | Redis is optional; confirm `REDIS_URL` or leave unset |
| History missing | Verify write permissions for `DATA_DIR` |

---
Built with ❤️ to keep online shopping honest.

