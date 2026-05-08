import { test, expect } from '@playwright/test';

/**
 * Chat-flow tests — currently SKIPPED in CI.
 *
 * Why skipped: the chat surface moved from / to /app/chat, which is auth-gated.
 * Running these end-to-end requires a logged-in browser context. The intended
 * fixture is a Playwright `storageState` snapshot from a one-time login of a
 * dedicated test account, persisted as a CI secret and consumed via
 * `test.use({ storageState: 'fixtures/auth.json' })`. That fixture doesn't
 * exist yet, so we keep the scenarios here as scaffolding — when the auth
 * fixture lands, swap `test.fixme` for `test` and re-point `goto('/')` at
 * `goto('/app/chat')` and these come back online.
 *
 * Selectors below were last validated against the InterestInk chat UI and
 * may need touch-up alongside the auth fixture.
 */

test.describe('Chat — refinement and recommendations [needs auth fixture]', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    await page.waitForLoadState('networkidle');
  });

  test.fixme('search displays companies in panel', async ({ page }) => {
    const input = page
      .locator('textarea[placeholder*="Who do you want to work with"], textarea[placeholder*="Ask anything"]')
      .first();
    await input.waitFor({ state: 'visible', timeout: 10000 });
    await input.fill('Show me fintech companies in Amsterdam');
    await input.press('Enter');

    await expect(page.locator('text="Show me fintech companies in Amsterdam"')).toBeVisible({ timeout: 5000 });

    const companyCards = page
      .locator('[class*="company"], [class*="Company"]')
      .filter({ has: page.locator('text=/Industry|Location|employees/i') });

    await expect(companyCards.first()).toBeVisible({ timeout: 30000 });
    expect(await companyCards.count()).toBeGreaterThan(0);
  });

  test.fixme('refinement updates results', async ({ page }) => {
    const input = page.locator('textarea').first();
    await input.fill('Show me tech companies in Berlin');
    await input.press('Enter');
    await page.waitForTimeout(3000);

    const cards = page
      .locator('[class*="company"], [class*="Company"]')
      .filter({ has: page.locator('text=/Industry|Location/i') });
    await expect(cards.first()).toBeVisible({ timeout: 30000 });

    const refine = page.locator('textarea[placeholder*="Ask anything"]').first();
    await refine.fill('only show startups');
    await refine.press('Enter');

    await expect(page.locator('text="only show startups"')).toBeVisible({ timeout: 5000 });
  });

  test.fixme('profile-driven search returns relevant companies', async ({ page }) => {
    const input = page.locator('textarea').first();
    await input.fill('I am a frontend developer with React experience, interested in remote work in fintech');
    await input.press('Enter');
    await expect(page.locator('text=/frontend developer.*React/i')).toBeVisible({ timeout: 5000 });
  });

  test.fixme('clarification flow handles vague queries', async ({ page }) => {
    const input = page.locator('textarea').first();
    await input.fill('Show me companies');
    await input.press('Enter');
    await expect(page.locator('text="Show me companies"')).toBeVisible({ timeout: 5000 });
  });

  test.fixme('chat input rejects empty submissions', async ({ page }) => {
    const input = page.locator('textarea').first();
    const sendButton = page.locator('button[aria-label*="Send"]').first();
    await expect(sendButton).toBeDisabled();
  });

  test.fixme('long queries are accepted', async ({ page }) => {
    const input = page.locator('textarea').first();
    const long = 'I am looking for companies that work with AI, ML, NLP, CV, and DL technologies. ' +
      'I prefer companies in major hubs like SF, NYC, London, or Berlin. I have 5 years of experience.';
    await input.fill(long);
    expect(await input.inputValue()).toBe(long);
  });

  test.fixme('special characters round-trip through chat', async ({ page }) => {
    const input = page.locator('textarea').first();
    const q = 'Show me companies with C++ & Java experience (remote-first) [Europe]';
    await input.fill(q);
    await input.press('Enter');
    await expect(page.locator(`text="${q}"`)).toBeVisible({ timeout: 10000 });
  });

  test.fixme('company card hover and save interactions', async ({ page }) => {
    const input = page.locator('textarea').first();
    await input.fill('Show me 5 tech companies in London');
    await input.press('Enter');

    const cards = page
      .locator('[class*="company"], [class*="Company"]')
      .filter({ has: page.locator('text=/Industry|Location/i') });
    await expect(cards.first()).toBeVisible({ timeout: 30000 });
    await cards.first().hover();
  });
});
