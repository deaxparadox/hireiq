# scripts/health-check.sh
#!/bin/bash

# Comprehensive health check script
echo "🏥 Performing health checks..."

NAMESPACE="career-advisor"
API_URL="http://localhost:8080"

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

# Check Kubernetes deployment
check_k8s() {
    echo "Checking Kubernetes deployment..."
    
    # Check pods
    PODS_READY=$(kubectl get pods -n $NAMESPACE -l app=career-advisor-api --no-headers | grep "Running" | wc -l)
    PODS_TOTAL=$(kubectl get pods -n $NAMESPACE -l app=career-advisor-api --no-headers | wc -l)
    
    if [ "$PODS_READY" -eq "$PODS_TOTAL" ] && [ "$PODS_READY" -gt 0 ]; then
        check_status "Pods ($PODS_READY/$PODS_TOTAL)" "OK"
    else
        check_status "Pods ($PODS_READY/$PODS_TOTAL)" "FAILED"
    fi
    
    # Check service
    SERVICE_STATUS=$(kubectl get service career-advisor-service -n $NAMESPACE -o jsonpath='{.status}' 2>/dev/null)
    if [ -n "$SERVICE_STATUS" ]; then
        check_status "Service" "OK"
    else
        check_status "Service" "FAILED"
    fi
}

# Check API endpoints
check_api() {
    echo "Checking API endpoints..."
    
    # Port forward for testing
    kubectl port-forward service/career-advisor-service 8080:80 -n $NAMESPACE &
    PF_PID=$!
    sleep 3
    
    # Health endpoint
    if curl -s -f "$API_URL/health" > /dev/null; then
        check_status "Health endpoint" "OK"
    else
        check_status "Health endpoint" "FAILED"
    fi
    
    # Initialize endpoint
    INIT_RESPONSE=$(curl -s -X POST "$API_URL/chat/initialize" -H "Content-Type: application/json" -d '{}')
    if echo "$INIT_RESPONSE" | grep -q "session_id"; then
        check_status "Initialize endpoint" "OK"
    else
        check_status "Initialize endpoint" "FAILED"
    fi
    
    # Kill port forward
    kill $PF_PID 2>/dev/null || true
}

# Check external dependencies
check_dependencies() {
    echo "Checking external dependencies..."
    
    # Google API (if configured)
    if [ -n "$GOOGLE_API_KEY" ]; then
        check_status "Google API Key" "CONFIGURED"
    else
        check_status "Google API Key" "MISSING"
    fi
    
    # Supabase (if configured)
    if [ -n "$SUPABASE_URL" ] && [ -n "$SUPABASE_ANON_KEY" ]; then
        check_status "Supabase" "CONFIGURED"
    else
        check_status "Supabase" "LOCAL FALLBACK"
    fi
}

# Main health check
main() {
    echo "🏥 Career Advisor Bot Health Check"
    echo "=================================="
    
    check_k8s
    echo
    check_api
    echo
    check_dependencies
    echo
    
    echo "Health check completed!"
}

main "$@"