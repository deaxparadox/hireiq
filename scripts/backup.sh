# scripts/backup.sh
#!/bin/bash
set -e

# Career Advisor Bot Backup Script
echo "💾 Creating backup of Career Advisor Bot data..."

NAMESPACE="career-advisor"
BACKUP_DIR="backups/$(date +%Y%m%d_%H%M%S)"
KUBECTL_CONTEXT="production"

mkdir -p $BACKUP_DIR

log_info() {
    echo -e "\033[0;32m[INFO]\033[0m $1"
}

# Backup database
backup_database() {
    log_info "Backing up database..."
    
    # Get pod name
    POD_NAME=$(kubectl get pods -n $NAMESPACE -l app=career-advisor-api -o jsonpath='{.items[0].metadata.name}')
    
    if [ -z "$POD_NAME" ]; then
        echo "Error: No running pods found"
        exit 1
    fi
    
    # Copy database file
    kubectl cp $NAMESPACE/$POD_NAME:/app/backend/data/career_advisor.db $BACKUP_DIR/career_advisor.db
    
    log_info "Database backup completed"
}

# Backup configuration
backup_config() {
    log_info "Backing up configuration..."
    
    # Export secrets (without values for security)
    kubectl get secret career-advisor-secrets -n $NAMESPACE -o yaml > $BACKUP_DIR/secrets-template.yaml
    
    # Export all manifests
    kubectl get all -n $NAMESPACE -o yaml > $BACKUP_DIR/manifests.yaml
    
    log_info "Configuration backup completed"
}

# Create backup archive
create_archive() {
    log_info "Creating backup archive..."
    
    tar -czf "${BACKUP_DIR}.tar.gz" -C backups $(basename $BACKUP_DIR)
    rm -rf $BACKUP_DIR
    
    log_info "Backup archive created: ${BACKUP_DIR}.tar.gz"
}

main() {
    backup_database
    backup_config
    create_archive
    
    log_info "✅ Backup completed successfully!"
}

main "$@"
