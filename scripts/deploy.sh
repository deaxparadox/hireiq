#!/bin/bash
set -e

# Career Advisor Bot Simple Deployment Script
echo "🚀 Starting Career Advisor Bot..."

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

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    if [ ! -f "backend/.env" ]; then
        log_error "backend/.env file not found. Please create it from backend/.env.example"
        exit 1
    fi
    
    if [ ! -d "backend/venv" ]; then
        log_error "Python virtual environment not found. Please run: cd backend && python -m venv venv"
        exit 1
    fi
    
    if [ ! -d "frontend/node_modules" ]; then
        log_error "Node modules not found. Please run: cd frontend && npm install"
        exit 1
    fi
    
    log_info "Prerequisites check passed"
}

# Start backend server
start_backend() {
    log_info "Starting backend server..."
    
    cd backend
    source venv/bin/activate
    
    # Check if server is already running
    if curl -s http://localhost:8000/health >/dev/null 2>&1; then
        log_warn "Backend server already running on port 8000"
    else
        log_info "Starting backend on port 8000..."
        python main.py &
        BACKEND_PID=$!
        echo $BACKEND_PID > ../backend.pid
        
        # Wait for server to start
        sleep 5
        
        if curl -s http://localhost:8000/health >/dev/null 2>&1; then
            log_info "Backend started successfully (PID: $BACKEND_PID)"
        else
            log_error "Backend failed to start"
            exit 1
        fi
    fi
    
    cd ..
}

# Start frontend server
start_frontend() {
    log_info "Starting frontend server..."
    
    cd frontend
    
    # Check if server is already running
    if curl -s http://localhost:3000 >/dev/null 2>&1; then
        log_warn "Frontend server already running on port 3000"
    else
        log_info "Starting frontend on port 3000..."
        npm run dev &
        FRONTEND_PID=$!
        echo $FRONTEND_PID > ../frontend.pid
        
        log_info "Frontend started (PID: $FRONTEND_PID)"
    fi
    
    cd ..
}

# Main deployment flow
main() {
    log_info "Starting deployment process..."
    
    check_prerequisites
    start_backend
    start_frontend
    
    log_info "🎉 Career Advisor Bot started successfully!"
    log_info ""
    log_info "Access your application:"
    log_info "  Frontend: http://localhost:3000"
    log_info "  Backend API: http://localhost:8000"
    log_info "  API Docs: http://localhost:8000/docs"
    log_info ""
    log_info "To stop the servers:"
    log_info "  ./scripts/stop.sh"
}

# Run deployment
main "$@"