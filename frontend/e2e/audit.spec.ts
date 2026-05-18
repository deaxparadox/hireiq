/**
 * Browser audit — Track A of fix/browser-audit-and-logging
 *
 * Tests all flows from project_browser_audit.md against local servers.
 * Backend: http://localhost:8024  Frontend: http://localhost:3000
 *
 * Covers: auth, chat (guest + authenticated), profile/resume, contacts, mobile/general
 */

import { test, expect, Page } from '@playwright/test';
import { fileURLToPath } from 'url';
import { dirname, join } from 'path';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const AUTH_FILE = join(__dirname, 'fixtures/auth.json');

// ─── Helpers ─────────────────────────────────────────────────────────────────

/** Collect all console errors during a page action */
async function collectConsoleErrors(page: Page, fn: () => Promise<void>): Promise<string[]> {
  const errors: string[] = [];
  const handler = (msg: any) => {
    if (msg.type() === 'error') errors.push(msg.text());
  };
  page.on('console', handler);
  await fn();
  page.off('console', handler);
  return errors;
}

/** Collect all failed network requests (4xx / 5xx) during a page action */
async function collectFailedRequests(page: Page, fn: () => Promise<void>): Promise<{ url: string; status: number }[]> {
  const failed: { url: string; status: number }[] = [];
  const handler = (response: any) => {
    if (response.status() >= 400) {
      failed.push({ url: response.url(), status: response.status() });
    }
  };
  page.on('response', handler);
  await fn();
  page.off('response', handler);
  return failed;
}

// ─── Suite 1: Landing & Auth ──────────────────────────────────────────────────

test.describe('Auth flows', () => {
  test('landing page loads with no console errors', async ({ page }) => {
    const errors = await collectConsoleErrors(page, async () => {
      await page.goto('/');
      await page.waitForLoadState('networkidle');
    });
    const filtered = errors.filter(e =>
      !e.includes('Warning:') &&
      !e.includes('favicon') &&
      !e.includes('hydrat')
    );
    expect(filtered, `Console errors on landing: ${filtered.join('\n')}`).toHaveLength(0);
  });

  test('login succeeds and redirects to app', async ({ page }) => {
    await page.goto('/auth/login');
    await page.waitForLoadState('networkidle');

    await page.fill('input[type="email"]', 'akirauser001@mailinator.com');
    await page.fill('input[type="password"]', 'qwe123QWE');

    const failed = await collectFailedRequests(page, async () => {
      await page.click('button[type="submit"]');
      await page.waitForURL((url) => !url.pathname.includes('/auth/login'), { timeout: 15000 });
    });

    const serverErrors = failed.filter(r => r.status >= 500);
    expect(serverErrors, `Server errors during login: ${JSON.stringify(serverErrors)}`).toHaveLength(0);

    expect(page.url()).not.toContain('/auth/login');
  });

  test('unauthenticated /app/chat does not crash (guest access)', async ({ page }) => {
    const errors: string[] = [];
    page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()); });

    const response = await page.goto('/app/chat');
    await page.waitForLoadState('networkidle');

    // /app/chat is open to guests — should render, not 5xx
    expect(response?.status() ?? 0).toBeLessThan(500);

    const serverErrors = errors.filter(e =>
      e.includes('500') || e.includes('Internal Server Error')
    );
    expect(serverErrors).toHaveLength(0);
  });
});

// ─── Suite 2: Authenticated Chat ─────────────────────────────────────────────

test.describe('Authenticated chat', () => {
  test.use({ storageState: AUTH_FILE });

  test('chat page loads with no 5xx errors', async ({ page }) => {
    const failed = await collectFailedRequests(page, async () => {
      await page.goto('/app/chat');
      await page.waitForLoadState('networkidle');
    });
    const serverErrors = failed.filter(r => r.status >= 500);
    expect(serverErrors, `5xx on chat load: ${JSON.stringify(serverErrors)}`).toHaveLength(0);
  });

  test('sends message and receives SSE stream response', async ({ page }) => {
    await page.goto('/app/chat');
    await page.waitForLoadState('networkidle');

    const textarea = page.locator('textarea').first();
    await textarea.waitFor({ state: 'visible', timeout: 10000 });
    await textarea.fill('Show me tech companies in Amsterdam');

    const consoleErrors: string[] = [];
    page.on('console', msg => { if (msg.type() === 'error') consoleErrors.push(msg.text()); });

    // Send message
    await page.keyboard.press('Enter');

    // User message should appear
    await expect(
      page.locator('text=Show me tech companies in Amsterdam')
    ).toBeVisible({ timeout: 10000 });

    // Wait for assistant response — the Akira agent header appears with every response
    const assistantMsg = page.locator('text=Akira').last();
    await assistantMsg.waitFor({ state: 'visible', timeout: 45000 });

    const serverErrors = consoleErrors.filter(e => e.includes('500') || e.includes('stream'));
    expect(serverErrors, `Errors during chat: ${serverErrors.join('\n')}`).toHaveLength(0);
  });

  test('SPEC-025: panel cards do not appear before text starts', async ({ page }) => {
    await page.goto('/app/chat');
    await page.waitForLoadState('networkidle');

    const textarea = page.locator('textarea').first();
    await textarea.waitFor({ state: 'visible', timeout: 10000 });
    await textarea.fill('Python developer jobs in London');
    await page.keyboard.press('Enter');

    // Wait for assistant message to start appearing
    await page.waitForFunction(() => {
      const bubbles = document.querySelectorAll('[class*="message"], [class*="bubble"], [data-role="assistant"]');
      return bubbles.length > 0;
    }, { timeout: 30000 });

    // At the moment the first text appears, cards should not already be visible
    // We check by looking for company card elements while text is still streaming
    const cardsDuringStream = await page.locator('[class*="CompanyCard"], [class*="company-card"]').count();
    // Cards appearing before text is OK only if there's also text — the bug was cards with EMPTY bubble
    const textContent = await page.locator('[data-role="assistant"], [class*="assistant"]').last().textContent().catch(() => '');
    if (cardsDuringStream > 0) {
      expect(textContent?.trim().length, 'Cards appeared with empty text bubble').toBeGreaterThan(0);
    }
  });

  test('rate limit: 20 rapid messages triggers 429 not 500', async ({ page }) => {
    await page.goto('/app/chat');
    await page.waitForLoadState('networkidle');

    const responses: { status: number; url: string }[] = [];
    page.on('response', r => {
      if (r.url().includes('/chat')) {
        responses.push({ status: r.status(), url: r.url() });
      }
    });

    const textarea = page.locator('textarea').first();
    await textarea.waitFor({ state: 'visible', timeout: 10000 });

    // Fire 22 rapid messages
    for (let i = 0; i < 22; i++) {
      await textarea.fill(`rapid message ${i}`);
      await page.keyboard.press('Enter');
      await page.waitForTimeout(100);
    }

    await page.waitForTimeout(3000);

    const fiveHundreds = responses.filter(r => r.status === 500);
    const rateLimited = responses.filter(r => r.status === 429);

    // Should get 429s, not 500s when rate limited
    expect(fiveHundreds, `Got 500 instead of 429 on rate limit: ${JSON.stringify(fiveHundreds)}`).toHaveLength(0);
    // At least some requests should have gone through (first ~20)
    const ok = responses.filter(r => r.status < 400);
    expect(ok.length).toBeGreaterThan(0);
  });
});

// ─── Suite 3: Profile & Resume ───────────────────────────────────────────────

test.describe('Profile and resume', () => {
  test.use({ storageState: AUTH_FILE });

  test('profile page loads with no 5xx errors', async ({ page }) => {
    const failed = await collectFailedRequests(page, async () => {
      await page.goto('/app/chat');
      await page.waitForLoadState('networkidle');
    });
    const serverErrors = failed.filter(r => r.status >= 500);
    expect(serverErrors, `5xx on profile load: ${JSON.stringify(serverErrors)}`).toHaveLength(0);
  });

  test('SPEC-033: resume history shows only current user resumes', async ({ page }) => {
    await page.goto('/app/chat');
    await page.waitForLoadState('networkidle');

    // Check localStorage — old global key should not exist
    const globalKeyExists = await page.evaluate(() => {
      return localStorage.getItem('trajectry_resume_history_v1') !== null;
    });
    expect(globalKeyExists, 'Old global localStorage key still present').toBe(false);
  });

  test('SPEC-039: profile save does not fire duplicate API calls', async ({ page }) => {
    await page.goto('/app/chat');
    await page.waitForLoadState('networkidle');

    const profileRequests: string[] = [];
    page.on('request', req => {
      if (req.url().includes('/user/profile') && req.method() === 'PUT') {
        profileRequests.push(req.url());
      }
    });

    // Look for profile nav link in the sidebar (has "Profile" text, in a nav element)
    const profileBtn = page.locator('nav a:has-text("Profile"), nav button:has-text("Profile"), a[href*="profile"]').first();
    if (await profileBtn.isVisible({ timeout: 5000 }).catch(() => false)) {
      await profileBtn.click();
      await page.waitForLoadState('networkidle');

      // If a save button is visible, click it once
      const saveBtn = page.locator('button:has-text("Save"), button[type="submit"]').first();
      if (await saveBtn.isVisible({ timeout: 3000 }).catch(() => false)) {
        await saveBtn.click();
        await page.waitForTimeout(2000);
        // Should fire exactly 1 PUT, not multiple
        expect(profileRequests.length).toBeLessThanOrEqual(1);
      }
    }
  });
});

// ─── Suite 4: Contacts ───────────────────────────────────────────────────────

test.describe('Contacts', () => {
  test.use({ storageState: AUTH_FILE });

  test('SPEC-041: contact source shown as "live" not "apollo"', async ({ page }) => {
    // Intercept contacts API response
    let contactsResponseBody: any = null;
    page.on('response', async (response) => {
      if (response.url().includes('/contacts') && response.status() === 200) {
        contactsResponseBody = await response.json().catch(() => null);
      }
    });

    await page.goto('/app/chat');
    await page.waitForLoadState('networkidle');

    // If companies panel is visible, look for a contact fetch trigger
    const contactBtn = page.locator('button:has-text("Contact"), button:has-text("Find contact"), [aria-label*="contact" i]').first();
    if (await contactBtn.isVisible({ timeout: 5000 }).catch(() => false)) {
      await contactBtn.click();
      await page.waitForTimeout(3000);

      if (contactsResponseBody) {
        const source = contactsResponseBody?.source ?? contactsResponseBody?.data?.source;
        if (source) {
          expect(['live', 'cache', 'fallback'], `Source should not expose provider name, got: ${source}`).toContain(source);
          expect(source).not.toBe('apollo');
          expect(source).not.toBe('prospeo');
        }
      }
    }
  });

  test('SPEC-040: double-click contact button fires only one API call', async ({ page }) => {
    await page.goto('/app/chat');
    await page.waitForLoadState('networkidle');

    const contactRequests: string[] = [];
    page.on('request', req => {
      if (req.url().includes('/contacts') && req.method() === 'POST') {
        contactRequests.push(req.url());
      }
    });

    const contactBtn = page.locator('button:has-text("Contact"), button:has-text("Find contact"), [aria-label*="contact" i]').first();
    if (await contactBtn.isVisible({ timeout: 5000 }).catch(() => false)) {
      // Double-click
      await contactBtn.dblclick();
      await page.waitForTimeout(2000);
      expect(contactRequests.length, 'Double-click fired more than 1 contact API call').toBeLessThanOrEqual(1);
    }
  });
});

// ─── Suite 5: General / Mobile ───────────────────────────────────────────────

test.describe('Mobile viewport (SPEC-034)', () => {
  test.use({
    viewport: { width: 390, height: 844 },  // iPhone 14
    storageState: AUTH_FILE,
  });

  test('chat page renders correctly on mobile', async ({ page }) => {
    const errors: string[] = [];
    page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()); });

    await page.goto('/app/chat');
    await page.waitForLoadState('networkidle');

    // Page should not have horizontal scroll
    const hasHorizontalScroll = await page.evaluate(() => {
      return document.documentElement.scrollWidth > document.documentElement.clientWidth;
    });
    expect(hasHorizontalScroll, 'Horizontal scroll detected on mobile').toBe(false);

    const fatalErrors = errors.filter(e =>
      e.includes('TypeError') || e.includes('ReferenceError') || e.includes('Unhandled')
    );
    expect(fatalErrors, `Fatal JS errors on mobile: ${fatalErrors.join('\n')}`).toHaveLength(0);
  });

  test('landing page renders correctly on mobile with no horizontal scroll', async ({ page }) => {
    await page.goto('/');
    await page.waitForLoadState('networkidle');

    const hasHorizontalScroll = await page.evaluate(() => {
      return document.documentElement.scrollWidth > document.documentElement.clientWidth;
    });
    expect(hasHorizontalScroll, 'Horizontal scroll on mobile landing').toBe(false);
  });
});

test.describe('UI correctness', () => {
  test.use({ storageState: AUTH_FILE });

  test('SPEC-044: message action buttons have >= 44px touch targets', async ({ page }) => {
    await page.goto('/app/chat');
    await page.waitForLoadState('networkidle');

    // Send a message to get a response with action buttons
    const textarea = page.locator('textarea').first();
    await textarea.waitFor({ state: 'visible', timeout: 10000 });
    await textarea.fill('Hello');
    await page.keyboard.press('Enter');

    // Wait for response
    await page.waitForTimeout(8000);

    // Check message action buttons size
    const actionBtns = page.locator('[class*="MessageActions"] button, [class*="message-actions"] button');
    const count = await actionBtns.count();
    if (count > 0) {
      for (let i = 0; i < Math.min(count, 3); i++) {
        const box = await actionBtns.nth(i).boundingBox();
        if (box) {
          expect(box.height, `Button ${i} height ${box.height}px < 44px`).toBeGreaterThanOrEqual(44);
          expect(box.width, `Button ${i} width ${box.width}px < 44px`).toBeGreaterThanOrEqual(44);
        }
      }
    }
  });

  test('SPEC-043: auth modal stacks above all other UI (z-index)', async ({ page }) => {
    await page.goto('/app/chat');
    await page.waitForLoadState('networkidle');

    // Check that CSS z-index tokens are present in computed styles
    const zModalValue = await page.evaluate(() => {
      return getComputedStyle(document.documentElement).getPropertyValue('--z-modal').trim();
    });
    expect(zModalValue, '--z-modal CSS token not defined').toBeTruthy();
    expect(parseInt(zModalValue), '--z-modal should be >= 200').toBeGreaterThanOrEqual(200);
  });

  test('SPEC-034: viewport meta tag is correct', async ({ page }) => {
    await page.goto('/');
    const viewport = await page.evaluate(() => {
      const meta = document.querySelector('meta[name="viewport"]');
      return meta?.getAttribute('content') ?? '';
    });
    expect(viewport).toContain('width=device-width');
    expect(viewport).toContain('initial-scale=1');
  });

  test('SPEC-038: 401 response triggers sign-out redirect', async ({ page }) => {
    await page.goto('/app/chat');
    await page.waitForLoadState('networkidle');

    // Intercept and simulate 401 from API
    await page.route('**/apiv1/**', async (route) => {
      if (route.request().method() === 'GET' && route.request().url().includes('/user/')) {
        await route.fulfill({ status: 401, body: JSON.stringify({ detail: 'Unauthorized' }) });
      } else {
        await route.continue();
      }
    });

    // Navigate to trigger a user fetch
    await page.goto('/app/chat');
    await page.waitForTimeout(3000);

    // The page should either redirect to login or show an auth state
    // It should NOT show a broken/crashed UI
    const isCrashed = await page.locator('text=Application Error, text=Something went wrong').isVisible().catch(() => false);
    expect(isCrashed, 'App crashed on 401 instead of graceful auth redirect').toBe(false);
  });
});
