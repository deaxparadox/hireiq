# scripts/deploy.sh
#!/bin/bash
set -e

# Career Advisor Bot Deployment Script
echo "🚀 Deploying Career Advisor Bot..."

# Configuration
NAMESPACE="career-advisor"
DOCKER_IMAGE="career-advisor-bot:latest"
KUBECTL_CONTEXT="production"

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

# Verify prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    if ! command -v kubectl &> /dev/null; then
        log_error "kubectl is not installed"
        exit 1
    fi
    
    if ! command -v docker &> /dev/null; then
        log_error "docker is not installed"
        exit 1
    fi
    
    # Check if secrets exist
    if [ ! -f ".env" ]; then
        log_error ".env file not found. Please create it from .env.example"
        exit 1
    fi
    
    log_info "Prerequisites check passed"
}

# Build Docker image
build_image() {
    log_info "Building Docker image..."
    docker build -t $DOCKER_IMAGE .
    
    if [ $? -eq 0 ]; then
        log_info "Docker image built successfully"
    else
        log_error "Docker build failed"
        exit 1
    fi
}

# Create Kubernetes secrets from .env file
create_secrets() {
    log_info "Creating Kubernetes secrets..."
    
    # Create namespace if it doesn't exist
    kubectl create namespace $NAMESPACE --dry-run=client -o yaml | kubectl apply -f -
    
    # Delete existing secret if it exists
    kubectl delete secret career-advisor-secrets -n $NAMESPACE --ignore-not-found
    
    # Create secret from .env file
    kubectl create secret generic career-advisor-secrets \
        --from-env-file=.env \
        -n $NAMESPACE
    
    log_info "Secrets created successfully"
}

# Deploy to Kubernetes
deploy_k8s() {
    log_info "Deploying to Kubernetes..."
    
    # Apply all Kubernetes manifests
    kubectl apply -f kubernetes/ -n $NAMESPACE
    
    # Wait for deployment to be ready
    log_info "Waiting for deployment to be ready..."
    kubectl rollout status deployment/career-advisor-api -n $NAMESPACE --timeout=300s
    
    if [ $? -eq 0 ]; then
        log_info "Deployment successful"
    else
        log_error "Deployment failed"
        exit 1
    fi
}

# Verify deployment
verify_deployment() {
    log_info "Verifying deployment..."
    
    # Check pod status
    kubectl get pods -n $NAMESPACE
    
    # Test health endpoint
    log_info "Testing health endpoint..."
    
    # Port forward for testing
    kubectl port-forward service/career-advisor-service 8080:80 -n $NAMESPACE &
    PF_PID=$!
    
    sleep 5
    
    if curl -f http://localhost:8080/health > /dev/null 2>&1; then
        log_info "Health check passed"
    else
        log_warn "Health check failed - check logs"
    fi
    
    # Kill port forward
    kill $PF_PID 2>/dev/null || true
}

# Main deployment flow
main() {
    log_info "Starting deployment process..."
    
    check_prerequisites
    build_image
    create_secrets
    deploy_k8s
    verify_deployment
    
    log_info "🎉 Deployment completed successfully!"
    log_info "Monitor your deployment with:"
    log_info "  kubectl get pods -n $NAMESPACE"
    log_info "  kubectl logs -f deployment/career-advisor-api -n $NAMESPACE"
}

# Run deployment
main "$@"
