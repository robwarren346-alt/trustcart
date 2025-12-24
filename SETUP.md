# 🛠️ TrustCart AI Service - Setup Guide

Complete setup guide for local development.

## ⚡ Quick Setup (5 minutes)

```bash
# 1. Navigate to service directory
cd ai_service

# 2. Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Install and setup Ollama
# Download from: https://ollama.com
# Start Ollama service:
ollama serve

# In another terminal, pull a model:
ollama pull llama3.2

# 5. Configure environment
cp ENV_TEMPLATE.txt .env
# Edit .env if needed (default settings work for local Ollama)

# 6. Run!
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Visit http://localhost:8000/docs (in debug mode) to explore the API.

## 🔑 Required Setup

### Ollama Installation
1. Visit https://ollama.com and download for your OS
2. Install and start: `ollama serve`
3. Pull a model: `ollama pull llama3.2` (or `llama3.1`, `mistral`, etc.)
4. Verify it's running: `ollama list`

### Upstash Redis (Optional)
1. Visit https://upstash.com/
2. Create a Redis database
3. Copy the connection string
4. Add it to `.env` as `REDIS_URL` (include password in the URI or set `REDIS_PASSWORD`)

## 📝 Configure .env

Edit `ai_service/.env` after copying the template:

```bash
# Ollama (defaults work for local setup)
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama3.2

# Optional caching
redis_url=redis://default:password@host:6379

# Local storage
DATA_DIR=data
HISTORY_FILENAME=history.json
HISTORY_MAX_ENTRIES=200

# Development
DEBUG=true
```

## 🧪 Test Your Setup

### 1. Health Check
```bash
curl http://localhost:8000/api/health
```
Expected response:
```json
{
  "status": "ok",
  "version": "0.2.0",
  "timestamp": "2025-..."
}
```

### 2. Test Analysis
```bash
curl -X POST http://localhost:8000/api/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "product_url": "https://www.amazon.com/dp/EXAMPLE",
    "max_reviews": 5
  }'
```
⚠️ Replace the URL with an actual product page that allows scraping.

## 📁 Project Structure
```
ai_service/
├── app/
│   ├── main.py           # FastAPI app entry point
│   ├── models/           # Data schemas & validators
│   ├── routes/           # API endpoints
│   ├── services/         # Core logic (AI, scraper, cache, storage)
│   └── utils/            # Helpers (config, logging)
├── ENV_TEMPLATE.txt      # Environment template
├── requirements.txt      # Dependencies
├── README.md             # Full docs
└── SETUP.md              # This guide
```

## 🔍 Verify Everything Works
- [ ] ✅ Virtual environment created
- [ ] ✅ Dependencies installed
- [ ] ✅ Ollama installed and running
- [ ] ✅ Model pulled (e.g., `llama3.2`)
- [ ] ✅ Health check returns 200
- [ ] ✅ History file created under `DATA_DIR`
- [ ] ✅ API docs load at `/docs` when `DEBUG=true`
- [ ] ✅ No unexpected errors in logs

## 🎯 Next Steps
1. **Explore API**: http://localhost:8000/docs
2. **Read docs**: `README.md`
3. **Deploy**: See `DEPLOYMENT.md`
4. **Customize**: Adjust services or storage as needed

## 🐛 Common Issues

### "Module not found"
```bash
pip install -r requirements.txt
```

### "AI analyzer service not available"
- Ensure Ollama is running: `ollama serve`
- Check model is available: `ollama list`
- Restart the server after editing `.env`

### "History missing"
- Confirm the process can write to `DATA_DIR`
- Check file permissions or change the path in `.env`

### "Crawl4AI failed"
- Some sites block automated access
- Try different product URLs
- Respect robots.txt and platform policies

## 🔗 Useful Links
- **API Docs**: http://localhost:8000/docs
- **Health**: http://localhost:8000/api/health
- **Root**: http://localhost:8000/

---
Happy coding! 🚀

