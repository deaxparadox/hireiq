import { test, expect, type Page } from '@playwright/test';

/**
 * Example test patterns for Career Advisor Bot
 *
 * This file demonstrates common testing patterns and utilities
 * that can be reused across different test files.
 *
 * NOT intended to be run as part of the main test suite.
 * Use as reference when writing new tests.
 */

// ==============================================================================
// HELPER FUNCTIONS
// ==============================================================================

/**
 * Helper: Wait for chat to be ready.
 *
 * NOTE: the chat UI moved to /app/chat behind auth after the rebrand.
 * This helper is kept as a reference for future auth-aware tests; it
 * targets the post-login chat surface, not the public landing page.
 * For landing-page smoke checks, see smoke.spec.ts directly.
 */
async function waitForChatReady(page: Page) {
  await page.goto('/app/chat');
  await page.waitForLoadState('networkidle');
  // Chat surface marker — adjust once an auth fixture is in place and we
  // can confirm the actual heading/landmark inside /app/chat.
  await expect(page.locator('textarea').first()).toBeVisible({ timeout: 10000 });
}

/**
 * Helper: Send a chat message
 */
async function sendChatMessage(page: Page, message: string) {
  const input = page.locator('textarea').first();
  await input.waitFor({ state: 'visible', timeout: 10000 });
  await input.fill(message);
  await input.press('Enter');
  await expect(page.locator(`text="${message}"`)).toBeVisible({ timeout: 5000 });
}

/**
 * Helper: Wait for bot response
 */
async function waitForBotResponse(page: Page, timeout = 30000) {
  // Wait for typing indicator to appear and disappear
  await page.waitForTimeout(2000);

  // Get last bot message
  const botResponse = page.locator('[class*="message"], [class*="bubble"]').filter({
    hasNot: page.locator('[class*="user"]')
  }).last();

  await expect(botResponse).toBeVisible({ timeout });
  return botResponse;
}

/**
 * Helper: Get company cards from page
 */
async function getCompanyCards(page: Page) {
  const cards = page.locator('[class*="company"], [class*="Company"]').filter({
    has: page.locator('text=/Industry|Location/i')
  });

  await expect(cards.first()).toBeVisible({ timeout: 30000 });
  return cards;
}

/**
 * Helper: Get first company card details
 */
async function getFirstCompanyDetails(page: Page) {
  const cards = await getCompanyCards(page);
  const firstCard = cards.first();

  const name = await firstCard.locator('h3, [class*="font-semibold"]').first().textContent();
  const text = await firstCard.textContent();

  return {
    name: name?.trim() || '',
    fullText: text?.trim() || '',
    element: firstCard
  };
}

// ==============================================================================
// EXAMPLE TEST PATTERNS
// ==============================================================================

test.describe('Example Test Patterns (Reference Only)', () => {

  // ==============================================================================
  // PATTERN 1: Basic Chat Flow
  // ==============================================================================
  test.skip('pattern: basic chat interaction', async ({ page }) => {
    // Step 1: Wait for app to load
    await waitForChatReady(page);

    // Step 2: Send message
    await sendChatMessage(page, 'Show me tech companies');

    // Step 3: Wait for and verify response
    const response = await waitForBotResponse(page);
    expect(await response.textContent()).toBeTruthy();

    // Step 4: Get company cards
    const cards = await getCompanyCards(page);
    expect(await cards.count()).toBeGreaterThan(0);
  });

  // ==============================================================================
  // PATTERN 2: Multi-Turn Conversation
  // ==============================================================================
  test.skip('pattern: multi-turn conversation', async ({ page }) => {
    await waitForChatReady(page);

    // Turn 1: Initial query
    await sendChatMessage(page, 'I want to work in fintech');
    await waitForBotResponse(page);

    // Turn 2: Add location
    await sendChatMessage(page, 'in Amsterdam');
    await waitForBotResponse(page);

    // Turn 3: Refine size
    await sendChatMessage(page, 'only show startups');
    const finalResponse = await waitForBotResponse(page);

    // Verify context was maintained
    const responseText = await finalResponse.textContent();
    expect(responseText?.toLowerCase()).toMatch(/fintech|amsterdam|startup/i);
  });

  // ==============================================================================
  // PATTERN 3: Asserting on Company Cards
  // ==============================================================================
  test.skip('pattern: verify company card content', async ({ page }) => {
    await waitForChatReady(page);
    await sendChatMessage(page, 'Show me AI companies in London');
    await waitForBotResponse(page);

    const cards = await getCompanyCards(page);
    const firstCard = cards.first();

    // Assert on required fields
    await expect(firstCard.locator('h3')).toBeVisible(); // Company name
    await expect(firstCard.locator('text=/Industry/i')).toBeVisible(); // Industry
    await expect(firstCard.locator('text=/London/i')).toBeVisible(); // Location

    // Get and verify company details
    const details = await getFirstCompanyDetails(page);
    expect(details.name).toBeTruthy();
    expect(details.fullText).toContain('London');
  });

  // ==============================================================================
  // PATTERN 4: Interaction with Company Cards
  // ==============================================================================
  test.skip('pattern: interact with company card', async ({ page }) => {
    await waitForChatReady(page);
    await sendChatMessage(page, 'Show me companies in Berlin');
    await waitForBotResponse(page);

    const cards = await getCompanyCards(page);
    const firstCard = cards.first();

    // Hover over card
    await firstCard.hover();
    await page.waitForTimeout(500); // Wait for hover animation

    // Click save button
    const saveButton = firstCard.locator('button:has([class*="Heart"])').first();
    if (await saveButton.isVisible()) {
      await saveButton.click();
      await page.waitForTimeout(1000);
    }

    // Click card to open website
    await firstCard.click();
    // Note: This might open a new tab/window in real scenario
  });

  // ==============================================================================
  // PATTERN 5: Waiting for Async Operations
  // ==============================================================================
  test.skip('pattern: wait for async operations', async ({ page }) => {
    await waitForChatReady(page);

    // Method 1: Wait for specific element
    await sendChatMessage(page, 'tech companies');
    await page.waitForSelector('[class*="company"]', { timeout: 30000 });

    // Method 2: Wait for network idle
    await sendChatMessage(page, 'more companies');
    await page.waitForLoadState('networkidle');

    // Method 3: Wait for function condition
    await page.waitForFunction(() => {
      return document.querySelectorAll('[class*="company"]').length > 0;
    }, { timeout: 30000 });

    // Method 4: Wait with expect (auto-waits)
    const cards = page.locator('[class*="company"]');
    await expect(cards.first()).toBeVisible({ timeout: 30000 });
  });

  // ==============================================================================
  // PATTERN 6: Error Handling
  // ==============================================================================
  test.skip('pattern: handle errors gracefully', async ({ page }) => {
    await waitForChatReady(page);

    // Try to find element with timeout handling
    const cards = page.locator('[class*="company"]');
    const isVisible = await cards.first().isVisible({ timeout: 5000 }).catch(() => false);

    if (isVisible) {
      // Element found, proceed
      expect(await cards.count()).toBeGreaterThan(0);
    } else {
      // Element not found, handle gracefully
      const errorMsg = page.locator('text=/error|no results/i');
      await expect(errorMsg).toBeVisible();
    }
  });

  // ==============================================================================
  // PATTERN 7: Testing Input Validation
  // ==============================================================================
  test.skip('pattern: input validation', async ({ page }) => {
    await waitForChatReady(page);

    const input = page.locator('textarea').first();
    const sendButton = page.locator('button[aria-label*="Send"]').first();

    // Test 1: Empty input should disable send button
    await input.fill('');
    await expect(sendButton).toBeDisabled();

    // Test 2: Text input should enable send button
    await input.fill('test message');
    await expect(sendButton).toBeEnabled();

    // Test 3: Long input should be accepted
    const longText = 'a'.repeat(1000);
    await input.fill(longText);
    expect(await input.inputValue()).toHaveLength(1000);

    // Test 4: Special characters should be handled
    await input.fill('Test @#$%^&*()');
    expect(await input.inputValue()).toBe('Test @#$%^&*()');
  });

  // ==============================================================================
  // PATTERN 8: Testing Responsive Behavior
  // ==============================================================================
  test.skip('pattern: responsive design', async ({ page, viewport }) => {
    // Test on mobile viewport
    await page.setViewportSize({ width: 375, height: 667 });
    await waitForChatReady(page);

    // Mobile-specific checks
    const heading = page.locator('h1');
    await expect(heading).toBeVisible();

    // Test on tablet viewport
    await page.setViewportSize({ width: 768, height: 1024 });
    await page.reload();
    await waitForChatReady(page);

    // Test on desktop viewport
    await page.setViewportSize({ width: 1920, height: 1080 });
    await page.reload();
    await waitForChatReady(page);
  });

  // ==============================================================================
  // PATTERN 9: Taking Screenshots for Debugging
  // ==============================================================================
  test.skip('pattern: screenshots for debugging', async ({ page }) => {
    await waitForChatReady(page);

    // Take full page screenshot
    await page.screenshot({ path: 'screenshots/full-page.png', fullPage: true });

    // Take element screenshot
    const heading = page.locator('h1');
    await heading.screenshot({ path: 'screenshots/heading.png' });

    // Take screenshot before assertion
    await sendChatMessage(page, 'test query');
    await page.screenshot({ path: 'screenshots/before-response.png' });

    await waitForBotResponse(page);
    await page.screenshot({ path: 'screenshots/after-response.png' });
  });

  // ==============================================================================
  // PATTERN 10: Checking Accessibility
  // ==============================================================================
  test.skip('pattern: accessibility checks', async ({ page }) => {
    await waitForChatReady(page);

    // Check ARIA labels
    const input = page.locator('textarea');
    const ariaLabel = await input.getAttribute('aria-label');
    expect(ariaLabel).toBeTruthy();

    // Check keyboard navigation
    await input.press('Tab'); // Should move focus
    await page.keyboard.press('Enter'); // Should trigger action

    // Check button accessibility
    const sendButton = page.locator('button[aria-label*="Send"]');
    await expect(sendButton).toHaveAttribute('aria-label');
  });

  // ==============================================================================
  // PATTERN 11: Parallel Test Execution
  // ==============================================================================
  test.describe.configure({ mode: 'parallel' });

  test.skip('pattern: parallel test 1', async ({ page }) => {
    await waitForChatReady(page);
    await sendChatMessage(page, 'test 1');
    // Each parallel test gets its own page instance
  });

  test.skip('pattern: parallel test 2', async ({ page }) => {
    await waitForChatReady(page);
    await sendChatMessage(page, 'test 2');
    // Runs simultaneously with test 1
  });

  // ==============================================================================
  // PATTERN 12: Custom Fixtures
  // ==============================================================================
  const testWithAuth = test.extend<{ authenticatedPage: Page }>({
    authenticatedPage: async ({ page }, use) => {
      // Set up authentication
      await page.goto('/');
      // Perform login steps...
      await use(page);
      // Cleanup after test
    },
  });

  testWithAuth.skip('pattern: using custom fixture', async ({ authenticatedPage }) => {
    // Use authenticated page
    await authenticatedPage.goto('/dashboard');
    // Test authenticated features
  });

  // ==============================================================================
  // PATTERN 13: Network Mocking
  // ==============================================================================
  test.skip('pattern: mock API responses', async ({ page }) => {
    // Intercept API request
    await page.route('**/api/chat', (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          message: 'Mocked response',
          companies: [
            { name: 'Test Company', industry: 'Tech' }
          ]
        })
      });
    });

    await waitForChatReady(page);
    await sendChatMessage(page, 'test query');

    // Should get mocked response
    await expect(page.locator('text="Mocked response"')).toBeVisible();
  });

  // ==============================================================================
  // PATTERN 14: Conditional Logic Based on Page State
  // ==============================================================================
  test.skip('pattern: conditional test logic', async ({ page }) => {
    await waitForChatReady(page);
    await sendChatMessage(page, 'show companies');
    await waitForBotResponse(page);

    // Check if companies were returned
    const hasCompanies = await page.locator('[class*="company"]').count() > 0;

    if (hasCompanies) {
      // Test company card interactions
      const cards = await getCompanyCards(page);
      expect(await cards.count()).toBeGreaterThan(0);
    } else {
      // Verify "no results" message
      const noResults = page.locator('text=/no.*found|no.*results/i');
      await expect(noResults).toBeVisible();
    }
  });

  // ==============================================================================
  // PATTERN 15: Testing Real-Time Updates
  // ==============================================================================
  test.skip('pattern: real-time updates', async ({ page }) => {
    await waitForChatReady(page);

    // Watch for typing indicator
    const typingIndicator = page.locator('[class*="typing"], .animate-pulse');

    await sendChatMessage(page, 'test query');

    // Typing indicator should appear
    await expect(typingIndicator).toBeVisible({ timeout: 5000 });

    // Typing indicator should disappear when response arrives
    await expect(typingIndicator).not.toBeVisible({ timeout: 30000 });

    // Response should be visible
    const response = await waitForBotResponse(page);
    await expect(response).toBeVisible();
  });
});

// ==============================================================================
// UTILITY FUNCTIONS FOR REUSE
// ==============================================================================

/**
 * Verify search results contain expected content
 */
async function verifySearchResults(page: Page, expectedContent: string | RegExp) {
  const cards = await getCompanyCards(page);
  const firstCard = cards.first();
  const text = await firstCard.textContent();

  if (typeof expectedContent === 'string') {
    expect(text?.toLowerCase()).toContain(expectedContent.toLowerCase());
  } else {
    expect(text).toMatch(expectedContent);
  }
}

/**
 * Clear chat and start fresh
 */
async function clearChatHistory(page: Page) {
  // This would depend on your UI implementation
  // Example: Click clear button if available
  const clearButton = page.locator('button:has-text("Clear"), button:has-text("New Chat")');
  if (await clearButton.isVisible()) {
    await clearButton.click();
  } else {
    // Fallback: Reload page
    await page.reload();
    await waitForChatReady(page);
  }
}

/**
 * Extract all company names from current results
 */
async function getCompanyNames(page: Page): Promise<string[]> {
  const cards = await getCompanyCards(page);
  const count = await cards.count();
  const names: string[] = [];

  for (let i = 0; i < count; i++) {
    const card = cards.nth(i);
    const name = await card.locator('h3, [class*="font-semibold"]').first().textContent();
    if (name) {
      names.push(name.trim());
    }
  }

  return names;
}

// Export helpers for use in other test files
export {
  waitForChatReady,
  sendChatMessage,
  waitForBotResponse,
  getCompanyCards,
  getFirstCompanyDetails,
  verifySearchResults,
  clearChatHistory,
  getCompanyNames
};
