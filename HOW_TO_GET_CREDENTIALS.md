# 🔑 How to Get Ollama Running

## 1️⃣ Install Ollama

### macOS:
```bash
curl -fsSL https://ollama.com/install.sh | sh
```

### Linux:
```bash
curl -fsSL https://ollama.com/install.sh | sh
```

### Windows:
1. Visit **https://ollama.com/download**
2. Download the Windows installer
3. Run the installer
4. Ollama will be available in your system

### Verify Installation:
```bash
ollama --version
```

---

## 2️⃣ Start Ollama Service

```bash
# Start the Ollama server (leave this running)
ollama serve
```

The server will run on `http://localhost:11434` by default.

> **Note:** On some systems, Ollama may start automatically as a service. Check with `ollama list` - if it works, you're good!

---

## 3️⃣ Pull a Model

In a **new terminal window** (keep `ollama serve` running):

```bash
# Pull the default model (llama3.2 - recommended)
ollama pull llama3.2
```

### Other Available Models:
```bash
ollama pull llama3.1        # Larger, more capable
ollama pull mistral         # Fast and efficient
ollama pull codellama       # Good for code analysis
ollama pull llama2          # Older but stable
```

### List Downloaded Models:
```bash
ollama list
```

---

## 4️⃣ Configure TrustCart

Edit your `.env` file:

```env
# Ollama Configuration (defaults work for local setup)
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama3.2
OLLAMA_FALLBACK_MODEL=llama3.2
```

---

## 5️⃣ Upstash Redis (Optional - for caching)

### Step-by-Step:

1. Go to **https://upstash.com/**
2. Sign up or log in
3. Click **"Create Database"** → choose **Redis**
4. Select the **free tier**
5. Choose a region close to you
6. Copy the **connection string** (looks like):
   ```
   redis://default:XXXXX@us1-example.upstash.io:6379
   ```

### Add to `.env`:
```env
REDIS_URL=redis://default:YOUR_PASSWORD@your-db.upstash.io:6379
```

---

## 🎯 Quick Test

After setup, test your Ollama connection:

```bash
# Test Ollama directly
ollama run llama3.2 "Say hi!"

# Should respond with a greeting
```

---

## 🆘 Troubleshooting

### "Connection refused" or "Ollama not found"
- Make sure Ollama is installed: `ollama --version`
- Start the service: `ollama serve`
- Check it's running: `curl http://localhost:11434`

### "Model not found"
- Pull the model first: `ollama pull llama3.2`
- Verify it's downloaded: `ollama list`

### "Out of memory"
- Try a smaller model: `ollama pull llama3.2` (instead of llama3.1)
- Close other applications
- Check available RAM (models need 4-8GB typically)

---

## 🌟 Benefits of Ollama

✅ **100% Free** - No API keys or billing  
✅ **Private** - All data stays on your machine  
✅ **Fast** - No network latency  
✅ **Offline** - Works without internet  

---

## 📚 Resources

- Ollama website: https://ollama.com
- Model library: https://ollama.com/library
- GitHub: https://github.com/ollama/ollama
- Discord community: https://discord.gg/ollama
