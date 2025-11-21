#!/bin/bash

# TrustCart AI Service Stop Script

echo "🛑 Stopping TrustCart services..."

# Stop uvicorn
echo "  → Stopping FastAPI server..."
pkill -f "uvicorn app.main:app" 2>/dev/null
if [ $? -eq 0 ]; then
    echo "    ✅ FastAPI server stopped"
else
    echo "    ℹ️  FastAPI server not running"
fi

sleep 1

# Stop Ollama (check if running as service or user process)
echo "  → Stopping Ollama service..."
if systemctl is-active --quiet ollama 2>/dev/null; then
    # Ollama is running as systemd service
    sudo systemctl stop ollama 2>/dev/null && echo "    ✅ Ollama systemd service stopped" || echo "    ⚠️  Couldn't stop Ollama service (may need sudo)"
elif pgrep -f "ollama serve" >/dev/null 2>&1; then
    # Ollama is running as user process
    pkill -f "ollama serve" 2>/dev/null && echo "    ✅ Ollama process stopped" || echo "    ⚠️  Couldn't stop Ollama"
else
    echo "    ℹ️  Ollama not running"
fi

echo ""
echo "✅ Shutdown complete"

