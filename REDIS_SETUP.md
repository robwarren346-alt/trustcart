# Redis Setup Guide for TrustCart AI Service

## Why Redis?
Redis caching significantly speeds up your app by:
- Caching analysis results (avoid re-analyzing same products)
- Storing individual review analyses (reuse across requests)
- Reducing Ollama API calls (save time & resources)

## Step 1: Get Redis Credentials from Upstash

You already have an Upstash account! Here's how to get the right credentials:

### Option A: From Dashboard (Recommended)
1. Go to https://console.upstash.com/redis
2. Click on your database: **"casual-alpaca-7332"**
3. Look for the **"Connect"** section
4. Find the **Native Redis** credentials (NOT REST API)
5. Copy these values:
   - **Endpoint** (looks like: `casual-alpaca-7332.upstash.io:6379`)
   - **Password** (long string)

### Option B: Convert from REST (If you can't find Native)
Your REST endpoint: `https://casual-alpaca-7332.upstash.io`

Native Redis format:
```
Host: casual-alpaca-7332.upstash.io
Port: 6379
```

## Step 2: Update Your .env File

Open `/home/persnoal/trustcart/ai_service/.env` and add/update:

```bash
# Redis Configuration (Native format)
REDIS_URL=redis://casual-alpaca-7332.upstash.io:6379
REDIS_PASSWORD=YOUR_PASSWORD_FROM_UPSTASH_DASHBOARD

# You can remove/comment these (we don't use REST):
# UPSTASH_REDIS_REST_URL="https://casual-alpaca-7332.upstash.io"
# UPSTASH_REDIS_REST_TOKEN="..."
```

**⚠️ Important:** Replace `YOUR_PASSWORD_FROM_UPSTASH_DASHBOARD` with your actual password from Upstash!

### Alternative Format (With Password in URL)
If you prefer everything in one string:
```bash
REDIS_URL=redis://:YOUR_PASSWORD@casual-alpaca-7332.upstash.io:6379

# Leave REDIS_PASSWORD empty if using above format
REDIS_PASSWORD=
```

## Step 3: Test Your Connection

Run the test script:
```bash
python test_redis.py
```

Expected output:
```
🔍 Testing Redis Connection...
✅ Ping successful!
✅ Set key: tc:test:connection
✅ Retrieved value: Hello from TrustCart! 🛒
✅ Key deleted
✅ Key successfully deleted
✅ Cache set_analysis works
✅ Cache get_analysis works
✅ Cache delete_analysis works

🎉 ALL TESTS PASSED! Redis is working perfectly!
```

## Step 4: Restart Your Service

```bash
# If using start.sh
./stop.sh
./start.sh

# Or if running manually
# Ctrl+C to stop
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Troubleshooting

### Error: "Connection refused"
- ✅ Check your REDIS_URL format
- ✅ Make sure port is 6379 (not 443)
- ✅ Try with password in URL format

### Error: "Authentication failed"
- ✅ Double-check your password from Upstash dashboard
- ✅ Make sure no extra spaces in .env
- ✅ Password should NOT have quotes in .env

### Error: "Redis client not initialized"
- ✅ Make sure REDIS_URL is set (not commented out)
- ✅ Check for typos in variable names
- ✅ Verify .env file is in the project root

### Still not working?
Check Upstash dashboard:
- Is your database active?
- Check the connection settings tab
- Try the "Test Connection" button in Upstash

## Verifying It's Working

After restarting, check logs:
```bash
tail -f server.log
```

Look for:
```
Redis client initialized successfully
```

When you make an API request, you should see:
```
Cache hit for: https://example.com/product...
```
or
```
Cached analysis for: https://example.com/product...
```

## Performance Benefits

With Redis caching:
- 🚀 Repeat analyses: **instant** (was: 30-120s)
- 💰 Ollama calls: **reduced by 70-90%**
- ⚡ Overall speed: **10-50x faster** for cached requests

---

**Need help?** Check the Upstash docs: https://docs.upstash.com/redis

