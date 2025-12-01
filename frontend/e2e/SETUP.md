# E2E Test Setup Guide

Quick guide to get E2E tests running for the first time.

## One-Time Setup

### Step 1: Install Dependencies

```bash
cd /Users/amritabhui/Desktop/career-advisor-bot/frontend
npm install
```

This installs all npm packages including Playwright.

### Step 2: Install Playwright Browsers

```bash
npx playwright install
```

This downloads browser binaries (Chromium, Firefox, WebKit) needed for testing.

**Note:** Browsers are ~500MB total. First-time installation may take a few minutes.

### Step 3: Verify Installation

```bash
npx playwright --version
```

Should output something like: `Version 1.48.0`

## Running Your First Test

### Option 1: Quick Test Run (Recommended for First Time)

```bash
npm run test:e2e:headed
```

This runs tests with the browser visible so you can see what's happening.

**What to expect:**
1. Frontend dev server starts automatically
2. Browser window opens
3. Tests execute one by one
4. Browser closes when tests complete
5. Results are displayed in terminal

### Option 2: Interactive UI Mode (Best for Development)

```bash
npm run test:e2e:ui
```

This opens Playwright's UI where you can:
- Click individual tests to run them
- See test code and execution side-by-side
- Watch tests in slow motion
- Time-travel debug failures

### Option 3: Headless Mode (CI/Production)

```bash
npm run test:e2e
```

Runs all tests in the background without opening browser windows.

## Prerequisites Checklist

Before running tests, ensure:

- [ ] **Frontend dependencies installed**: `npm install` completed successfully
- [ ] **Playwright browsers installed**: `npx playwright install` completed
- [ ] **Backend is running** (or will start manually):
  ```bash
  cd /Users/amritabhui/Desktop/career-advisor-bot/backend
  source venv/bin/activate
  python main.py
  ```
  **Note:** Backend must be running at `http://localhost:8000` for tests to work

- [ ] **Backend database is initialized**: Supabase connection or local SQLite

## Environment Setup

### Backend Server

The tests expect the backend API to be available. You have two options:

#### Option A: Manual Backend Startup (Recommended)

Before running tests:

```bash
# Terminal 1 - Backend
cd /Users/amritabhui/Desktop/career-advisor-bot/backend
source venv/bin/activate
python main.py

# Terminal 2 - Tests
cd /Users/amritabhui/Desktop/career-advisor-bot/frontend
npm run test:e2e:ui
```

#### Option B: Use Existing Backend

If backend is already running (e.g., for development), tests will connect to it automatically.

### Environment Variables (Optional)

Create `.env.local` in frontend directory if you need custom URLs:

```bash
# frontend/.env.local
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## Test Execution Flow

1. **Playwright config reads** `playwright.config.ts`
2. **Web server starts**: `npm run dev` (if not already running)
3. **Tests wait** for `http://localhost:3000` to be ready
4. **Tests execute** in parallel (or sequentially on CI)
5. **Results generated**: HTML report in `playwright-report/`

## Troubleshooting First-Time Issues

### Issue: "npx: command not found"

**Solution:** Install Node.js
```bash
# macOS with Homebrew
brew install node

# Verify
node --version
npm --version
```

### Issue: "playwright: command not found"

**Solution:** Playwright not installed
```bash
npm install
npx playwright install
```

### Issue: "Browser not found"

**Solution:** Install browser binaries
```bash
npx playwright install chromium firefox webkit
```

### Issue: "Error: connect ECONNREFUSED 127.0.0.1:3000"

**Solution:** Frontend server isn't starting

Check if port 3000 is available:
```bash
lsof -ti:3000
```

If something is using port 3000:
```bash
# Kill the process
lsof -ti:3000 | xargs kill -9

# Or run frontend on different port
PORT=3001 npm run dev
```

Then update `playwright.config.ts`:
```typescript
baseURL: 'http://localhost:3001'
```

### Issue: "Error: connect ECONNREFUSED 127.0.0.1:8000"

**Solution:** Backend server not running

Start backend:
```bash
cd backend
source venv/bin/activate
python main.py
```

Verify backend is running:
```bash
curl http://localhost:8000/health
```

Should return:
```json
{"status": "healthy", "version": "1.0.0"}
```

### Issue: Tests timeout waiting for elements

**Possible causes:**
1. Backend is slow to respond (LLM calls take time)
2. Network issues
3. Selector is incorrect

**Solutions:**
- Increase timeout in test: `await expect(element).toBeVisible({ timeout: 60000 })`
- Check backend logs for errors
- Use `page.pause()` to inspect page state:
  ```typescript
  test('my test', async ({ page }) => {
    await page.pause(); // Opens inspector
  });
  ```

### Issue: Tests fail with "Session closed" or "Target closed"

**Solution:** Browser crashed

Try:
```bash
# Reinstall browsers
npx playwright install --force

# Run with more verbose logging
DEBUG=pw:browser npm run test:e2e
```

## Next Steps

After successful setup:

1. **Run all tests**: `npm run test:e2e`
2. **View report**: `npm run test:e2e:report`
3. **Write your first test**: See `e2e/README.md`
4. **Set up CI**: Add tests to GitHub Actions (see README)

## Quick Reference

```bash
# Install everything (one-time)
npm install && npx playwright install

# Run tests interactively
npm run test:e2e:ui

# Run tests headless
npm run test:e2e

# Run tests with browser visible
npm run test:e2e:headed

# Debug specific test
npm run test:e2e:debug

# View last test report
npm run test:e2e:report

# Run specific test file
npx playwright test e2e/smoke.spec.ts

# Run tests on specific browser
npx playwright test --project=chromium

# Update Playwright
npm install @playwright/test@latest
npx playwright install
```

## System Requirements

- **Node.js**: v18 or higher
- **npm**: v8 or higher
- **RAM**: 4GB minimum (8GB recommended)
- **Disk Space**: 1GB for browsers and dependencies
- **OS**: macOS, Linux, or Windows

## Getting Help

- **Playwright Docs**: https://playwright.dev
- **Test README**: `e2e/README.md`
- **Project Issues**: GitHub Issues

## Verification Checklist

After setup, verify everything works:

```bash
# 1. Check Node/npm versions
node --version  # Should be v18+
npm --version   # Should be v8+

# 2. Check Playwright installation
npx playwright --version

# 3. Check browsers installed
npx playwright list-files | grep chromium

# 4. Run a simple test
npm run test:e2e -- --grep "application loads correctly"

# 5. View the report
npm run test:e2e:report
```

If all steps succeed, you're ready to run the full test suite! 🚀
