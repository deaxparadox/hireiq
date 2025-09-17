#!/bin/bash

# Simple health check script for local development
echo "🏥 Performing health checks..."

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

check_status() {
    local service=$1
    local status=$2
    
    if [ "$status" = "OK" ]; then
        echo -e "  ${GREEN}✓${NC} $service"
    else
        echo -e "  ${RED}✗${NC} $service: $status"
    fi
}

# Check backend API
check_backend() {
    echo "Checking backend API..."
    
    # Health endpoint
    if curl -s -f "http://localhost:8000/health" > /dev/null; then
        check_status "Backend health endpoint" "OK"
    else
        check_status "Backend health endpoint" "FAILED - Is the backend running?"
    fi
    
    # Initialize endpoint
    INIT_RESPONSE=$(curl -s -X POST "http://localhost:8000/chat/initialize" -H "Content-Type: application/json" -d '{}' 2>/dev/null)
    if echo "$INIT_RESPONSE" | grep -q "session_id"; then
        check_status "Chat initialize endpoint" "OK"
    else
        check_status "Chat initialize endpoint" "FAILED"
    fi
}

# Check frontend
check_frontend() {
    echo "Checking frontend..."
    
    if curl -s "http://localhost:3000" > /dev/null 2>&1; then
        check_status "Frontend server" "OK"
    else
        check_status "Frontend server" "FAILED - Is the frontend running?"
    fi
}

# Check environment configuration
check_config() {
    echo "Checking configuration..."
    
    # Check backend .env
    if [ -f "backend/.env" ]; then
        check_status "Backend .env file" "OK"
        
        # Check required environment variables
        if grep -q "GOOGLE_API_KEY" backend/.env; then
            check_status "Google API Key" "CONFIGURED"
        else
            check_status "Google API Key" "MISSING"
        fi
        
        if grep -q "SUPABASE_URL" backend/.env && grep -q "SUPABASE_ANON_KEY" backend/.env; then
            check_status "Supabase configuration" "CONFIGURED"
        else
            check_status "Supabase configuration" "LOCAL FALLBACK"
        fi
    else
        check_status "Backend .env file" "MISSING"
    fi
    
    # Check virtual environment
    if [ -d "backend/venv" ]; then
        check_status "Python virtual environment" "OK"
    else
        check_status "Python virtual environment" "MISSING"
    fi
    
    # Check node modules
    if [ -d "frontend/node_modules" ]; then
        check_status "Frontend dependencies" "OK"
    else
        check_status "Frontend dependencies" "MISSING"
    fi
}

# Main health check
main() {
    echo "🏥 Career Advisor Bot Health Check"
    echo "=================================="
    
    check_config
    echo
    check_backend
    echo
    check_frontend
    echo
    
    echo "Health check completed!"
    echo ""
    echo "If services are not running, use: ./scripts/deploy.sh"
    echo "To stop services, use: ./scripts/stop.sh"
}

main "$@"