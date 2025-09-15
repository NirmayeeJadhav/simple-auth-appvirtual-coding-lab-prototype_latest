#!/bin/bash

echo "🐳 Starting Virtual Labs with Docker + WebSocket"
echo "================================================"

# Check if Docker is running
if ! docker info >/dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker first."
    exit 1
fi

echo "✅ Docker is running"

# Install Python dependencies
echo "📦 Installing Python dependencies..."
cd backend
pip install -r requirements.txt

# Build student environment image
echo "🔨 Building student environment Docker image..."
docker build -f Dockerfile.student -t virtual-labs-student:latest .

echo "🚀 Starting backend server..."
echo "Backend will be available at: http://localhost:8000"
echo "Frontend will be available at: http://localhost:3000"
echo ""
echo "Press Ctrl+C to stop"

# Start the backend
python -m uvicorn main_docker:app --host 0.0.0.0 --port 8000 --reload
