#!/bin/bash

# A2A Memory Layer Demo Startup Script
# This script starts both the backend API server and frontend development server

echo "🚀 Starting A2A Memory Layer Demo..."

# Check if we're in the right directory
if [ ! -d "backend" ] || [ ! -d "frontend" ]; then
    echo "❌ Error: Please run this script from the a2a-memory-system directory"
    exit 1
fi

# Function to kill background processes on exit
cleanup() {
    echo "🛑 Stopping services..."
    kill $BACKEND_PID $FRONTEND_PID 2>/dev/null
    exit 0
}

trap cleanup EXIT INT TERM

echo "🐍 Starting Python backend API server..."
cd backend

# Check if virtual environment exists, create if not
if [ ! -d "venv" ]; then
    echo "📦 Creating Python virtual environment..."
    python3 -m venv venv
    source venv/bin/activate
    pip install Flask Flask-CORS
else
    source venv/bin/activate
fi

python3 api.py &
BACKEND_PID=$!

# Wait a moment for backend to start
sleep 3

echo "⚛️ Starting Next.js frontend development server..."
cd ../frontend
npm run dev &
FRONTEND_PID=$!

echo ""
echo "✅ Demo is starting up!"
echo "📡 Backend API: http://localhost:5001"
echo "🌐 Frontend: http://localhost:3000"
echo ""
echo "💡 To try the demo:"
echo "   1. Open http://localhost:3000 in your browser"
echo "   2. Select an agent (Concierge, Order, or Support)"
echo "   3. Send messages like 'Remember that I prefer email'"
echo "   4. Watch real-time memory extraction and cross-agent sync!"
echo ""
echo "Press Ctrl+C to stop both servers"

# Wait for both processes
wait $BACKEND_PID $FRONTEND_PID