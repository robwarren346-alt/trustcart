#!/bin/bash

# Cleanup function to stop services when script exits
cleanup() {
    echo ""
    echo "🛑 Shutting down services..."
    
    # Stop uvicorn
    pkill -f "uvicorn app.main:app" 2>/dev/null
    
    # Stop Ollama
    pkill -f "ollama serve" 2>/dev/null
    
    echo "✅ Services stopped"
    exit 0
}

# Trap signals to cleanup
trap cleanup SIGINT SIGTERM EXIT

echo "🚀 Starting TrustCart Services..."
echo ""

# Check if Ollama is already running
if ! pgrep -f "ollama serve" > /dev/null; then
    echo "🤖 Starting Ollama service..."
    ollama serve > /dev/null 2>&1 &
    sleep 2
    echo "✅ Ollama started"
else
    echo "✅ Ollama already running"
fi

# Check if model is available
echo "🔍 Checking for Ollama model..."
if ! ollama list | grep -q "gemma2:2b"; then
    echo "⚠️  Model gemma2:2b not found!"
    echo "📥 Pulling gemma2:2b model (this may take a minute)..."
    ollama pull gemma2:2b
    echo "✅ Model ready"
else
    echo "✅ Model gemma2:2b ready"
fi

echo ""
echo "🌐 Starting FastAPI server..."

# Activate venv if it exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
