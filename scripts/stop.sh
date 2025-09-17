#!/bin/bash

# Career Advisor Bot Stop Script
echo "🛑 Stopping Career Advisor Bot..."

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

# Stop backend
if [ -f "backend.pid" ]; then
    BACKEND_PID=$(cat backend.pid)
    if kill -0 $BACKEND_PID 2>/dev/null; then
        log_info "Stopping backend server (PID: $BACKEND_PID)..."
        kill $BACKEND_PID
        rm backend.pid
    else
        log_warn "Backend PID file found but process not running"
        rm backend.pid
    fi
else
    log_info "No backend PID file found"
fi

# Stop frontend
if [ -f "frontend.pid" ]; then
    FRONTEND_PID=$(cat frontend.pid)
    if kill -0 $FRONTEND_PID 2>/dev/null; then
        log_info "Stopping frontend server (PID: $FRONTEND_PID)..."
        kill $FRONTEND_PID
        rm frontend.pid
    else
        log_warn "Frontend PID file found but process not running"
        rm frontend.pid
    fi
else
    log_info "No frontend PID file found"
fi

# Kill any remaining processes on the ports
log_info "Checking for remaining processes on ports 3000 and 8000..."
lsof -ti:3000 | xargs kill -9 2>/dev/null && log_info "Killed remaining processes on port 3000" || true
lsof -ti:8000 | xargs kill -9 2>/dev/null && log_info "Killed remaining processes on port 8000" || true

log_info "✅ Career Advisor Bot stopped"