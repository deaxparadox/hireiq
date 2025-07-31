# ===================================================================
# Makefile (goes in project root)
# ===================================================================
.PHONY: help install test lint format build run clean dev

# Colors for output
GREEN := \033[0;32m
YELLOW := \033[1;33m
RED := \033[0;31m
NC := \033[0m # No Color

# Default target - shows help
help:
	@echo "$(GREEN)Career Advisor Bot - Available Commands:$(NC)"
	@echo "========================================"
	@echo "$(YELLOW)Setup:$(NC)"
	@echo "  install     - Install all dependencies"
	@echo "  install-dev - Install development dependencies"
	@echo ""
	@echo "$(YELLOW)Development:$(NC)"
	@echo "  dev         - Start development server with auto-reload"
	@echo "  run         - Start production server"
	@echo "  test        - Run all tests"
	@echo "  test-watch  - Run tests in watch mode"
	@echo ""
	@echo "$(YELLOW)Code Quality:$(NC)"
	@echo "  lint        - Run all linting checks"
	@echo "  format      - Format code with black and isort"
	@echo "  type-check  - Run mypy type checking"
	@echo ""
	@echo "$(YELLOW)Docker:$(NC)"
	@echo "  build       - Build Docker image"
	@echo "  up          - Start with docker-compose"
	@echo "  down        - Stop docker-compose"
	@echo ""
	@echo "$(YELLOW)Utilities:$(NC)"
	@echo "  clean       - Clean up build artifacts"
	@echo "  logs        - View application logs"
	@echo "  shell       - Open Python shell with app context"

# Installation
install:
	@echo "$(GREEN)Installing dependencies...$(NC)"
	pip install -r requirements.txt

install-dev:
	@echo "$(GREEN)Installing development dependencies...$(NC)"
	pip install -r requirements.txt
	pip install -r requirements-dev.txt

# Development
dev:
	@echo "$(GREEN)Starting development server...$(NC)"
	cd backend && uvicorn main:app --reload --host 0.0.0.0 --port 8000

run:
	@echo "$(GREEN)Starting production server...$(NC)"
	cd backend && python main.py

# Testing
test:
	@echo "$(GREEN)Running tests...$(NC)"
	pytest tests/ -v --cov=backend --cov-report=html

test-unit:
	@echo "$(GREEN)Running unit tests...$(NC)"
	pytest tests/unit/ -v

test-integration:
	@echo "$(GREEN)Running integration tests...$(NC)"
	pytest tests/integration/ -v

test-watch:
	@echo "$(GREEN)Running tests in watch mode...$(NC)"
	pytest-watch tests/ -- -v

# Code Quality
lint:
	@echo "$(GREEN)Running linting checks...$(NC)"
	@echo "$(YELLOW)Running mypy...$(NC)"
	mypy backend/
	@echo "$(YELLOW)Running black check...$(NC)"
	black --check backend/
	@echo "$(YELLOW)Running isort check...$(NC)"
	isort --check-only backend/

format:
	@echo "$(GREEN)Formatting code...$(NC)"
	black backend/
	isort backend/

type-check:
	@echo "$(GREEN)Running type checks...$(NC)"
	mypy backend/

# Docker
build:
	@echo "$(GREEN)Building Docker image...$(NC)"
	docker build -t career-advisor-bot:latest .

up:
	@echo "$(GREEN)Starting services with docker-compose...$(NC)"
	docker-compose up -d

down:
	@echo "$(GREEN)Stopping docker-compose services...$(NC)"
	docker-compose down

logs:
	@echo "$(GREEN)Viewing application logs...$(NC)"
	docker-compose logs -f career-advisor-api

# Database
migrate:
	@echo "$(GREEN)Running database migrations...$(NC)"
	# Add your migration commands here
	@echo "No migrations defined yet"

seed:
	@echo "$(GREEN)Seeding database...$(NC)"
	# Add your seeding commands here
	@echo "No seeding defined yet"

# Utilities
clean:
	@echo "$(GREEN)Cleaning up...$(NC)"
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	rm -rf htmlcov/
	rm -rf .pytest_cache/
	rm -rf .coverage
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/

shell:
	@echo "$(GREEN)Opening Python shell...$(NC)"
	cd backend && python -c "from main import app; import asyncio; print('App loaded. Use app variable.')"

# Health check
health:
	@echo "$(GREEN)Checking application health...$(NC)"
	curl -f http://localhost:8000/health || echo "$(RED)Health check failed$(NC)"

# Performance testing
perf:
	@echo "$(GREEN)Running performance tests...$(NC)"
	locust -f performance/locustfile.py --host=http://localhost:8000

# Show current status
status:
	@echo "$(GREEN)System Status:$(NC)"
	@echo "Docker containers:"
	@docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}" || echo "Docker not running"
	@echo ""
	@echo "Python environment:"
	@which python
	@python --version