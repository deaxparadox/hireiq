# E2E Tests - Career Advisor Bot

This directory contains end-to-end (E2E) tests for the Career Advisor Bot frontend using Playwright.

## Overview

These smoke tests cover the most critical user journeys to ensure the application's core functionality works correctly:

1. **Search displays companies** - Basic search functionality returning company cards
2. **Refinement updates results** - Multi-turn conversations with search refinement
3. **Profile-driven search** - Personalized recommendations based on user profile
4. **Clarification interaction** - Bot asks clarifying questions for vague queries
5. **Application loads correctly** - Basic smoke test for app initialization
6. **Chat input functionality** - Input validation and message sending
7. **Company card interactions** - Interactive company cards with hover effects
8. **Error handling** - Edge cases like empty input, long queries, special characters

## Prerequisites

### 1. Install Dependencies

```bash
cd frontend
npm install
```

This will install Playwright and all required dependencies.

### 2. Install Playwright Browsers

```bash
npx playwright install
```

This downloads the browser binaries needed for testing (Chromium, Firefox, WebKit).

### 3. Ensure Backend is Running

The tests expect the backend API to be running at `http://localhost:8000` (or the URL specified in `BACKEND_URL` environment variable).

```bash
# In backend directory
cd backend
source venv/bin/activate
python main.py
```

## Running Tests

### Run all tests (headless mode)

```bash
npm run test:e2e
```

### Run tests with UI mode (interactive)

```bash
npm run test:e2e:ui
```

This opens Playwright's UI mode where you can:
- See all tests
- Run individual tests
- Watch tests in real-time
- Debug failures with time-travel debugging

### Run tests in headed mode (see browser)

```bash
npm run test:e2e:headed
```

### Debug a specific test

```bash
npm run test:e2e:debug
```

This opens the Playwright Inspector for step-by-step debugging.

### Run specific test file

```bash
npx playwright test e2e/smoke.spec.ts
```

### Run tests on specific browser

```bash
npx playwright test --project=chromium
npx playwright test --project=firefox
npx playwright test --project=webkit
```

### Run tests in parallel

```bash
npx playwright test --workers=4
```

## Viewing Test Reports

After running tests, view the HTML report:

```bash
npm run test:e2e:report
```

This opens an interactive HTML report showing:
- Test results and timings
- Screenshots of failures
- Video recordings of failed tests
- Detailed trace files for debugging

## Test Structure

### smoke.spec.ts

Main smoke test suite covering critical user journeys:

```typescript
test.describe('Career Advisor Smoke Tests', () => {
  test.beforeEach(async ({ page }) => {
    // Setup: Navigate to app
  });

  test('search displays companies in panel', async ({ page }) => {
    // Test implementation
  });

  // ... more tests
});
```

## Writing New Tests

### Basic Test Template

```typescript
import { test, expect } from '@playwright/test';

test.describe('Feature Name', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    await page.waitForLoadState('networkidle');
  });

  test('should do something', async ({ page }) => {
    // 1. Arrange - Set up test data
    const input = page.locator('textarea').first();

    // 2. Act - Perform actions
    await input.fill('test query');
    await input.press('Enter');

    // 3. Assert - Verify expectations
    await expect(page.locator('text="test query"')).toBeVisible();
  });
});
```

### Useful Selectors

```typescript
// Input field
page.locator('textarea').first()

// Company cards
page.locator('[class*="company"]').filter({
  has: page.locator('text=/Industry|Location/i')
})

// Bot messages
page.locator('[class*="message"]').filter({
  hasNot: page.locator('[class*="user"]')
})

// Send button
page.locator('button[aria-label*="Send"]')

// Save/Heart button
page.locator('button:has([class*="Heart"])')
```

### Common Assertions

```typescript
// Visibility
await expect(element).toBeVisible({ timeout: 30000 });

// Text content
await expect(element).toHaveText('expected text');

// Count
await expect(elements).toHaveCount(5);

// Enabled/Disabled
await expect(button).toBeEnabled();
await expect(button).toBeDisabled();

// Attribute
await expect(input).toHaveAttribute('placeholder', 'Type here');
```

## Configuration

### playwright.config.ts

Key configurations:

```typescript
{
  testDir: './e2e',              // Test directory
  timeout: 60000,                // Global timeout per test
  expect: { timeout: 10000 },    // Assertion timeout
  retries: process.env.CI ? 2 : 0, // Retry failed tests on CI
  workers: process.env.CI ? 1 : undefined, // Parallel workers

  use: {
    baseURL: 'http://localhost:3000',
    trace: 'on-first-retry',     // Trace on retry
    screenshot: 'only-on-failure', // Screenshot on failure
    video: 'retain-on-failure',  // Video on failure
  },

  webServer: {
    command: 'npm run dev',       // Start dev server
    url: 'http://localhost:3000',
    reuseExistingServer: !process.env.CI,
  }
}
```

### Environment Variables

Override configuration with environment variables:

```bash
# Frontend URL
FRONTEND_URL=http://localhost:3000 npm run test:e2e

# Backend URL (for reference in tests)
BACKEND_URL=http://localhost:8000 npm run test:e2e

# CI mode (stricter settings)
CI=true npm run test:e2e
```

## Debugging Tips

### 1. Use Playwright Inspector

```bash
npm run test:e2e:debug
```

- Step through tests line by line
- Inspect page elements
- View network requests
- Check console logs

### 2. Use UI Mode

```bash
npm run test:e2e:ui
```

- Time-travel debugging
- Watch mode for development
- Filter and run specific tests

### 3. Add Debug Logs

```typescript
test('my test', async ({ page }) => {
  console.log('Current URL:', page.url());

  const text = await element.textContent();
  console.log('Element text:', text);

  // Take screenshot for debugging
  await page.screenshot({ path: 'debug-screenshot.png' });
});
```

### 4. Pause Test Execution

```typescript
test('my test', async ({ page }) => {
  await page.pause(); // Opens inspector at this point
});
```

### 5. Slow Down Test Execution

```bash
npx playwright test --slow-mo=1000
```

## Best Practices

### 1. Use Data-Testid Attributes

For more stable selectors, add `data-testid` to components:

```typescript
// Component
<button data-testid="send-message-btn">Send</button>

// Test
await page.locator('[data-testid="send-message-btn"]').click();
```

### 2. Wait for Stable State

```typescript
// Wait for network to be idle
await page.waitForLoadState('networkidle');

// Wait for specific element
await page.waitForSelector('[data-testid="results"]');

// Use auto-waiting with assertions
await expect(element).toBeVisible(); // Automatically waits
```

### 3. Use Page Object Model

For complex tests, organize selectors into page objects:

```typescript
// pages/ChatPage.ts
export class ChatPage {
  constructor(private page: Page) {}

  get input() {
    return this.page.locator('textarea').first();
  }

  get sendButton() {
    return this.page.locator('button[aria-label*="Send"]');
  }

  async sendMessage(message: string) {
    await this.input.fill(message);
    await this.sendButton.click();
  }
}

// Test
const chatPage = new ChatPage(page);
await chatPage.sendMessage('Hello');
```

### 4. Handle Flaky Tests

```typescript
// Increase timeout for slow operations
await expect(element).toBeVisible({ timeout: 30000 });

// Retry specific actions
await page.waitForTimeout(1000); // Use sparingly

// Use waitFor with conditions
await page.waitForFunction(() => {
  return document.querySelectorAll('.company-card').length > 0;
});
```

### 5. Clean Up After Tests

```typescript
test.afterEach(async ({ page }) => {
  // Clear cookies/storage if needed
  await page.context().clearCookies();
});
```

## Continuous Integration

### GitHub Actions Example

```yaml
name: E2E Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-node@v3
        with:
          node-version: '18'

      - name: Install dependencies
        run: |
          cd frontend
          npm ci

      - name: Install Playwright Browsers
        run: npx playwright install --with-deps

      - name: Start Backend
        run: |
          cd backend
          source venv/bin/activate
          python main.py &

      - name: Run E2E Tests
        run: npm run test:e2e

      - name: Upload Test Results
        uses: actions/upload-artifact@v3
        if: always()
        with:
          name: playwright-report
          path: playwright-report/
```

## Troubleshooting

### Tests fail with "Timeout waiting for element"

- Increase timeout: `await expect(element).toBeVisible({ timeout: 30000 })`
- Check if element selector is correct
- Verify backend is responding correctly
- Use `page.pause()` to inspect page state

### Tests work locally but fail on CI

- Ensure consistent environment variables
- Check for timing differences (slower CI)
- Use `waitForLoadState('networkidle')` more liberally
- Increase global timeout in config

### Browser crashes or hangs

- Update Playwright: `npm install @playwright/test@latest`
- Reinstall browsers: `npx playwright install --force`
- Check system resources (memory, CPU)

### Can't find elements after bot response

- Bot responses are asynchronous
- Wait for typing indicator to disappear
- Use longer timeouts for API-dependent tests
- Add explicit waits: `await page.waitForTimeout(3000)`

## Additional Resources

- [Playwright Documentation](https://playwright.dev)
- [Playwright Best Practices](https://playwright.dev/docs/best-practices)
- [Playwright Selectors Guide](https://playwright.dev/docs/selectors)
- [Playwright Assertions](https://playwright.dev/docs/test-assertions)

## Contributing

When adding new tests:

1. Follow the existing test structure
2. Add clear comments explaining the test purpose
3. Use descriptive test names
4. Include success criteria in comments
5. Test both happy paths and edge cases
6. Update this README if adding new patterns or utilities
