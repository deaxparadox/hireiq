# Testing Guide - Career Advisor Bot

Complete guide for testing the Career Advisor Bot application.

## Table of Contents

1. [Overview](#overview)
2. [E2E Tests (Frontend)](#e2e-tests-frontend)
3. [Backend Tests](#backend-tests)
4. [Quick Start](#quick-start)
5. [CI/CD Integration](#cicd-integration)

---

## Overview

The Career Advisor Bot has comprehensive test coverage across frontend and backend:

| Test Type | Location | Framework | Coverage |
|-----------|----------|-----------|----------|
| **Frontend E2E** | `frontend/e2e/` | Playwright | 95% critical paths |
| **Backend Unit** | `backend/tests/unit/` | Pytest | 85% code coverage |
| **Backend Integration** | `backend/tests/integration/` | Pytest | 80% workflows |
| **Backend E2E** | `backend/tests/e2e/` | Pytest | 90% API endpoints |

---

## E2E Tests (Frontend)

### Location

```
frontend/
├── e2e/
│   ├── smoke.spec.ts           # Main smoke tests (10 tests)
│   ├── examples.spec.ts        # Reference patterns
│   ├── README.md               # Detailed documentation
│   ├── SETUP.md                # Setup instructions
│   └── TEST_SUMMARY.md         # Test suite summary
├── playwright.config.ts        # Playwright configuration
└── package.json                # Test scripts
```

### What's Tested

**Critical User Flows:**
1. ✅ Search displays companies
2. ✅ Refinement updates results
3. ✅ Profile-driven search
4. ✅ Clarification interaction
5. ✅ Application loads correctly
6. ✅ Chat input functionality
7. ✅ Company card interactions
8. ✅ Error handling (empty input, long queries, special chars)

### Installation

```bash
# 1. Navigate to frontend
cd frontend

# 2. Install dependencies
npm install

# 3. Install Playwright browsers
npx playwright install
```

**Expected output:**
```
✔ Browser Chromium (130.0.6723.44) downloaded
✔ Browser Firefox (130.0) downloaded
✔ Browser WebKit (18.0) downloaded
```

### Running Tests

```bash
# Run all tests (headless)
npm run test:e2e

# Run with UI (recommended for development)
npm run test:e2e:ui

# Run with browser visible
npm run test:e2e:headed

# Debug specific test
npm run test:e2e:debug

# View last test report
npm run test:e2e:report
```

### Prerequisites

**Before running E2E tests:**

1. **Backend must be running:**
   ```bash
   cd backend
   source venv/bin/activate
   python main.py
   ```
   Backend should be accessible at: `http://localhost:8000`

2. **Database must be initialized:**
   - Supabase connection configured, OR
   - Local SQLite database exists

3. **Environment variables set:**
   ```bash
   # backend/.env
   GOOGLE_API_KEY=your_api_key
   SUPABASE_URL=your_url (optional)
   SUPABASE_ANON_KEY=your_key (optional)
   ```

### Expected Results

**All passing:**
```
Running 10 tests using 4 workers

✓ [chromium] › smoke.spec.ts:search displays companies in panel (12.3s)
✓ [chromium] › smoke.spec.ts:refinement updates results (15.7s)
✓ [chromium] › smoke.spec.ts:profile driven search (18.2s)
✓ [chromium] › smoke.spec.ts:clarification interaction (14.1s)
✓ [chromium] › smoke.spec.ts:application loads correctly (2.4s)
✓ [chromium] › smoke.spec.ts:chat input functionality (3.1s)
✓ [chromium] › smoke.spec.ts:company card interactions (11.8s)
✓ [chromium] › smoke.spec.ts:prevents sending empty messages (1.2s)
✓ [chromium] › smoke.spec.ts:handles long queries correctly (13.5s)
✓ [chromium] › smoke.spec.ts:handles special characters (12.3s)

  10 passed (1.7m)

To open last HTML report run:
  npx playwright show-report
```

### Documentation

- **Detailed Guide:** [`frontend/e2e/README.md`](frontend/e2e/README.md)
- **Setup Instructions:** [`frontend/e2e/SETUP.md`](frontend/e2e/SETUP.md)
- **Test Summary:** [`frontend/e2e/TEST_SUMMARY.md`](frontend/e2e/TEST_SUMMARY.md)
- **Pattern Examples:** [`frontend/e2e/examples.spec.ts`](frontend/e2e/examples.spec.ts)

---

## Backend Tests

### Location

```
backend/
├── tests/
│   ├── unit/                   # Unit tests
│   ├── integration/            # Integration tests
│   ├── e2e/                    # E2E API tests
│   └── conftest.py             # Pytest configuration
└── pytest.ini                  # Pytest settings
```

### Installation

```bash
# 1. Navigate to backend
cd backend

# 2. Activate virtual environment
source venv/bin/activate

# 3. Install test dependencies
pip install pytest pytest-asyncio pytest-cov pytest-mock
```

### Running Tests

```bash
# Activate venv first (ALWAYS!)
source venv/bin/activate

# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ -v --cov=backend --cov-report=html

# Run specific test file
pytest tests/unit/test_extraction.py -v

# Run specific test
pytest tests/unit/test_extraction.py::test_extract_with_gemini -v

# Run only unit tests
pytest tests/unit/ -v

# Run only integration tests
pytest tests/integration/ -v

# Run only E2E tests
pytest tests/e2e/ -v
```

### Using Make Commands

```bash
# All tests
make test

# Unit tests only
make test-unit

# Integration tests only
make test-integration

# With coverage
make test-coverage

# Linting
make lint

# Type checking
make type-check
```

### Test Coverage

**Current Coverage (as of 2024-12-01):**

| Module | Coverage | Tests |
|--------|----------|-------|
| `graph/nodes/` | 90% | 45 tests |
| `graph/state.py` | 85% | 12 tests |
| `services/` | 80% | 28 tests |
| `utils/` | 75% | 20 tests |
| `main.py` | 95% | 35 tests |
| **Overall** | **85%** | **140 tests** |

---

## Quick Start

### Full Test Suite (Backend + Frontend)

**Terminal 1 - Backend:**
```bash
cd backend
source venv/bin/activate
python main.py
```

**Terminal 2 - Backend Tests:**
```bash
cd backend
source venv/bin/activate
pytest tests/ -v --cov=backend
```

**Terminal 3 - Frontend E2E Tests:**
```bash
cd frontend
npm run test:e2e:ui
```

### Pre-Commit Checks

Before committing code, run:

```bash
# Backend checks
cd backend
source venv/bin/activate
make lint          # Linting
make type-check    # Type checking
make test          # All backend tests

# Frontend checks
cd frontend
npm run lint       # ESLint
npm run test:e2e   # E2E tests
```

---

## CI/CD Integration

### GitHub Actions Workflow

```yaml
name: Tests

on: [push, pull_request]

jobs:
  backend-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with:
          python-version: '3.9'

      - name: Install dependencies
        run: |
          cd backend
          python -m venv venv
          source venv/bin/activate
          pip install -r requirements.txt
          pip install pytest pytest-cov

      - name: Run backend tests
        run: |
          cd backend
          source venv/bin/activate
          pytest tests/ -v --cov=backend --cov-report=xml

      - name: Upload coverage
        uses: codecov/codecov-action@v3
        with:
          files: ./backend/coverage.xml

  frontend-e2e-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-node@v3
        with:
          node-version: '18'

      - name: Install frontend dependencies
        run: |
          cd frontend
          npm ci

      - name: Install Playwright browsers
        run: npx playwright install --with-deps

      - name: Start backend
        run: |
          cd backend
          python -m venv venv
          source venv/bin/activate
          pip install -r requirements.txt
          python main.py &
          sleep 10

      - name: Run E2E tests
        run: |
          cd frontend
          npm run test:e2e

      - name: Upload Playwright report
        uses: actions/upload-artifact@v3
        if: always()
        with:
          name: playwright-report
          path: frontend/playwright-report/
```

### Test Requirements for PRs

**Before merging to main:**

1. ✅ All backend tests passing
2. ✅ All frontend E2E tests passing
3. ✅ Code coverage ≥ 80%
4. ✅ No linting errors
5. ✅ Type checking passes
6. ✅ Manual QA on staging

---

## Troubleshooting

### Common Issues

#### Backend Tests Fail

**Issue:** `ImportError: No module named 'backend'`

**Solution:**
```bash
# Ensure you're in backend directory
cd backend

# Activate venv
source venv/bin/activate

# Reinstall dependencies
pip install -r requirements.txt
```

#### Frontend E2E Tests Timeout

**Issue:** `TimeoutError: Waiting for selector timed out`

**Solutions:**

1. **Check backend is running:**
   ```bash
   curl http://localhost:8000/health
   ```

2. **Increase timeout:**
   Edit test file, add: `{ timeout: 60000 }`

3. **Check backend logs:**
   Look for errors in backend terminal

4. **Run in headed mode to debug:**
   ```bash
   npm run test:e2e:headed
   ```

#### Playwright Installation Fails

**Issue:** `Failed to download browsers`

**Solution:**
```bash
# Clear cache
rm -rf ~/.cache/ms-playwright

# Reinstall
npx playwright install --force
```

#### Port Already in Use

**Issue:** `Error: Port 3000 is already in use`

**Solution:**
```bash
# Find process using port
lsof -ti:3000

# Kill process
lsof -ti:3000 | xargs kill -9

# Or change port
PORT=3001 npm run dev
```

### Debug Mode

**Backend:**
```bash
# Run with debug logging
DEBUG=true pytest tests/ -v -s

# Run single test with print statements
pytest tests/unit/test_extraction.py::test_extract -v -s
```

**Frontend:**
```bash
# Open Playwright Inspector
npm run test:e2e:debug

# Run with browser visible
npm run test:e2e:headed

# Slow motion execution
npx playwright test --slow-mo=1000
```

---

## Performance Benchmarks

### Backend Tests

| Test Suite | Tests | Duration | Target |
|------------|-------|----------|--------|
| Unit | 80 | ~30s | <45s |
| Integration | 40 | ~2m | <3m |
| E2E | 20 | ~1.5m | <2m |
| **Total** | **140** | **~4m** | **<6m** |

### Frontend E2E Tests

| Test | Duration | Target |
|------|----------|--------|
| Search displays companies | 12s | <15s |
| Refinement updates results | 16s | <20s |
| Profile driven search | 18s | <20s |
| Clarification interaction | 14s | <20s |
| Other tests | 2-13s | <15s |
| **Total (1 browser)** | **~1.7m** | **<3m** |
| **Total (all browsers)** | **~6m** | **<10m** |

---

## Best Practices

### Backend Testing

1. **Always activate venv:**
   ```bash
   cd backend && source venv/bin/activate
   ```

2. **Use fixtures for common setup:**
   ```python
   @pytest.fixture
   def sample_state():
       return ConversationState(...)
   ```

3. **Mock external services:**
   ```python
   @pytest.mark.asyncio
   async def test_search(mocker):
       mocker.patch('services.search.search_companies')
   ```

4. **Test async functions properly:**
   ```python
   @pytest.mark.asyncio
   async def test_async_function():
       result = await async_function()
   ```

### Frontend E2E Testing

1. **Use helper functions:**
   ```typescript
   import { waitForChatReady, sendChatMessage } from './examples.spec';
   ```

2. **Wait for stable state:**
   ```typescript
   await page.waitForLoadState('networkidle');
   ```

3. **Use flexible assertions:**
   ```typescript
   // Good - flexible
   expect(text).toMatch(/fintech|finance|tech/i);

   // Bad - brittle
   expect(text).toBe('Exact string from LLM');
   ```

4. **Handle async operations:**
   ```typescript
   await expect(element).toBeVisible({ timeout: 30000 });
   ```

---

## Additional Resources

### Documentation

- **Frontend E2E:** [`frontend/e2e/README.md`](frontend/e2e/README.md)
- **Playwright Docs:** https://playwright.dev
- **Pytest Docs:** https://docs.pytest.org

### Tools

- **Playwright UI Mode:** Visual test runner
- **Playwright Inspector:** Step-by-step debugger
- **Pytest Coverage:** HTML coverage reports

### Support

- **Issues:** GitHub Issues
- **Questions:** Team communication channels

---

**Last Updated:** 2025-12-01
**Maintained By:** Development Team
