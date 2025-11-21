# 🚀 TrustCart AI Service - Deployment Guide

Step-by-step deployment instructions for production environments.

## 📋 Prerequisites
- Google Gemini API key
- Upstash (or compatible) Redis database **optional** for caching
- Deployment platform account (Render, Fly.io, Railway, Docker, etc.)

## 🔧 Pre-Deployment Setup

### 1. Gather Secrets
- **Gemini API**: https://ai.google.dev/
- **Redis (optional)**: https://upstash.com/

### 2. Test Locally
```bash
cd ai_service
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp ENV_TEMPLATE.txt .env
# edit .env with GEMINI_API_KEY (+ optional Redis URL)
uvicorn app.main:app --reload
```
Test endpoints:
- `curl http://localhost:8000/api/health`
- `curl -X POST http://localhost:8000/api/analyze -H "Content-Type: application/json" -d '{"product_url": "https://example.com"}'`

## 🌐 Deploy to Render

### Option 1: Web UI
1. Go to https://render.com/dashboard
2. Click "New +" → "Web Service"
3. Connect your repository
4. Configure:
   - **Name**: `trustcart-ai-service`
   - **Environment**: `Python 3`
   - **Root Directory**: `ai_service`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Add environment variables (Settings → Environment)
6. Deploy

### Option 2: render.yaml
```yaml
services:
  - type: web
    name: trustcart-ai-service
    env: python
    rootDir: ai_service
    buildCommand: pip install -r requirements.txt
    startCommand: uvicorn app.main:app --host 0.0.0.0 --port $PORT
    envVars:
      - key: GEMINI_API_KEY
        sync: false
      - key: REDIS_URL
        sync: false
      - key: REDIS_PASSWORD
        sync: false
      - key: DEBUG
        value: "false"
```
Deploy with:
```bash
render services:deploy
```

### Recommended Render Environment Variables
```
GEMINI_API_KEY=your_gemini_key
REDIS_URL=redis://default:xxx@xxx.upstash.io:6379   # optional
REDIS_PASSWORD=xxx                                  # optional if not embedded in URL
DATA_DIR=/var/data                                  # optional persistent volume mount
DEBUG=false
```
If you use a persistent directory, mount a Render disk and set `DATA_DIR` accordingly.

## 🚁 Deploy to Fly.io

### Setup
```bash
curl -L https://fly.io/install.sh | sh
fly auth login
cd ai_service
fly launch
```

### Configure Secrets
```bash
fly secrets set GEMINI_API_KEY="your_key"
fly secrets set REDIS_URL="redis://..."    # optional
fly secrets set REDIS_PASSWORD="..."       # optional
```

### Deploy
```bash
fly deploy
```

### fly.toml example
```toml
app = "trustcart-ai-service"
primary_region = "iad"

[http_service]
  internal_port = 8000
  force_https = true
  auto_stop_machines = true
  auto_start_machines = true
  min_machines_running = 0

[[vm]]
  cpu_kind = "shared"
  cpus = 1
  memory_mb = 512
```
Mount a Fly volume if you need persistent history storage and set `DATA_DIR` accordingly.

## 🐳 Deploy with Docker

### Build Image
```bash
cd ai_service
docker build -t trustcart-ai:latest .
```

### Run Container
```bash
docker run -d \
  -p 8000:8000 \
  --name trustcart-ai \
  --env-file .env \
  -v $(pwd)/data:/app/data \
  trustcart-ai:latest
```

### Docker Compose
```yaml
version: '3.8'

services:
  ai-service:
    build: .
    ports:
      - "8000:8000"
    env_file:
      - .env
    volumes:
      - ./data:/app/data
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/api/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
```
```bash
docker compose up -d
```

### Push to Registry
```bash
# Docker Hub
docker tag trustcart-ai:latest yourname/trustcart-ai:latest
docker push yourname/trustcart-ai:latest

# GitHub Container Registry
docker tag trustcart-ai:latest ghcr.io/yourusername/trustcart-ai:latest
docker push ghcr.io/yourusername/trustcart-ai:latest
```

## ☁️ Deploy to Railway (optional)
1. Go to https://railway.app
2. Create a new project → "Deploy from GitHub repo"
3. Set environment variables (`GEMINI_API_KEY`, optional Redis)
4. Railway detects FastAPI automatically
5. Optionally create a persistent volume and set `DATA_DIR`

## 🔒 Security Checklist
- [ ] Rotate Gemini API keys regularly
- [ ] Ensure `.env` is not checked into git
- [ ] Restrict CORS origins in production
- [ ] Mount persistent storage with correct ACLs for history JSON
- [ ] Configure HTTPS (Render/Fly handle TLS automatically)
- [ ] Enable logs/metrics on your platform

## 📊 Monitoring
- Health: `curl https://your-domain/api/health`
- Logs: platform dashboard (`fly logs`, Render logs, Docker logs, etc.)
- Metrics to watch: request count, latency, cache hit rate, Gemini usage

## 🔄 CI/CD (GitHub Actions example)
```yaml
name: Deploy

on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Deploy to Render
        uses: johnbeynon/render-deploy@v0.0.8
        with:
          service-id: ${{ secrets.RENDER_SERVICE_ID }}
          api-key: ${{ secrets.RENDER_API_KEY }}
```

## 🧪 Post-Deployment Smoke Test
```bash
curl https://your-domain/api/health
curl -X POST https://your-domain/api/analyze \
  -H "Content-Type: application/json" \
  -d '{"product_url": "https://example.com/product"}'
```

## 🐛 Troubleshooting
| Issue | Fix |
|-------|-----|
| 503 AI analyzer unavailable | Set `GEMINI_API_KEY` and redeploy |
| History not persisting | Ensure writable `DATA_DIR` (mount volume if needed) |
| Redis errors | Remove/clear `REDIS_URL` to disable caching |
| Slow scraping | Increase resources or adjust `MAX_REVIEWS_DEFAULT` |

---
Happy shipping! 🚀

