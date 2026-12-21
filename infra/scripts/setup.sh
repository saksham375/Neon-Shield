#!/bin/bash

# Neon-Shield Setup Script
# This script initializes the development environment

set -e

echo "🛡️  Neon-Shield v2.1 Setup"
echo "=========================="
echo ""

# Check prerequisites
echo "Checking prerequisites..."

# Check Node.js
if ! command -v node &> /dev/null; then
    echo "❌ Node.js is not installed. Please install Node.js 20 LTS"
    exit 1
fi

NODE_VERSION=$(node -v)
echo "✓ Node.js $NODE_VERSION"

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is not installed. Please install Python 3.11"
    exit 1
fi

PYTHON_VERSION=$(python3 --version)
echo "✓ $PYTHON_VERSION"

# Check Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install Docker"
    exit 1
fi

DOCKER_VERSION=$(docker --version)
echo "✓ $DOCKER_VERSION"

# Check Docker Compose
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose is not installed. Please install Docker Compose"
    exit 1
fi

echo "✓ Docker Compose"
echo ""

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo "Creating .env file from template..."
    cp .env.example .env
    echo "✓ .env file created"
    echo "  ⚠️  Please edit .env and add your API keys"
else
    echo "✓ .env file already exists"
fi

echo ""

# Install web dependencies
echo "Installing web dependencies..."
cd apps/web
npm install
cd ../..
echo "✓ Web dependencies installed"

echo ""

# Install server dependencies
echo "Installing server dependencies..."
cd apps/server
pip install -r requirements.txt
cd ../..
echo "✓ Server dependencies installed"

echo ""

# Install ML dependencies
echo "Installing ML dependencies..."
cd libs/ml
pip install -r requirements.txt
cd ../..
echo "✓ ML dependencies installed"

echo ""

# Create ML model directory
mkdir -p libs/ml/models
mkdir -p libs/ml/data
echo "✓ ML directories created"

echo ""

# Start infrastructure
echo "Starting infrastructure services..."
docker-compose up -d zookeeper kafka redis timescaledb
echo "✓ Infrastructure services started"

echo ""
echo "=========================================="
echo "🎉 Setup complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Edit .env file with your API keys"
echo "2. Start the backend server:"
echo "   cd apps/server && uvicorn main:socket_app --reload"
echo "3. Start the frontend (in a new terminal):"
echo "   cd apps/web && npm run dev"
echo "4. Open http://localhost:3000"
echo ""
echo "Optional:"
echo "- Train the ML model:"
echo "   cd libs/ml && python train.py"
echo "- Access Kafka UI at http://localhost:8080"
echo "- Access TimescaleDB at localhost:5432"
echo ""
echo "Happy hacking! 🚀"
