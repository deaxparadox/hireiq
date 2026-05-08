import { test, expect } from '@playwright/test';

/**
 * Smoke tests — landing page only.
 *
 * The home route ("/") is the marketing landing page since the rebrand from
 * InterestInk to Trajectry. The chat surface moved to /app/chat behind auth,
 * which means the chat-flow tests in chat-flows.spec.ts need a logged-in
 * fixture before they can run in CI. Until that lands, this file's job is
 * narrow: prove the landing page renders, the brand text is right, and the
 * primary CTAs route to the expected pages.
 *
 * If a test here fails, the public site is broken — that's the signal we want.
 */

test.describe('Landing page', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    await page.waitForLoadState('networkidle');
  });

  test('renders Trajectry hero', async ({ page }) => {
    // Hero h1 lives in HeroSection.tsx as `landing-h1-hero`. Asserting on
    // copy rather than the class so a className refactor doesn't break the
    // test, but copy-stable enough that a marketing tweak will surface here
    // as a fail (which is the right place to catch it).
    await expect(
      page.locator('h1', { hasText: 'Never apply to a random job again' })
    ).toBeVisible();

    await expect(
      page.getByText('Trajectry is an AI agent that understands you')
    ).toBeVisible();
  });

  test('document <title> is Trajectry', async ({ page }) => {
    await expect(page).toHaveTitle(/Trajectry/);
  });

  test('"Explore Matches" CTA routes to /app/chat', async ({ page }) => {
    const cta = page.getByRole('link', { name: /Explore Matches/i });
    await expect(cta).toBeVisible();
    await expect(cta).toHaveAttribute('href', '/app/chat');
  });

  test('"Personalise My Path" CTA routes to auth or matches', async ({ page }) => {
    // HeroSection.tsx routes this to /auth/signup when logged out and
    // /app/matches when logged in. CI runs unauthenticated, so it should be
    // the signup link.
    const cta = page.getByRole('link', { name: /Personalise My Path/i });
    await expect(cta).toBeVisible();
    await expect(cta).toHaveAttribute('href', '/auth/signup');
  });

  test('protected /app/chat redirects unauthenticated users', async ({ page }) => {
    // Direct navigation to a protected route should not render the chat
    // surface for an anonymous visitor. We assert we don't end up *on*
    // /app/chat without auth — the exact destination (/, /auth/login, etc.)
    // is implementation-defined and may change.
    const response = await page.goto('/app/chat');
    // The middleware / route may either redirect (final URL changes) or
    // render an auth wall. Either is acceptable; what's not acceptable is
    // landing on the chat UI as anonymous.
    const finalUrl = page.url();
    if (finalUrl.includes('/app/chat')) {
      // If we stayed on /app/chat, there must be an auth gate visible.
      const hasAuthGate = await page
        .getByText(/sign in|log in|sign up|please log/i)
        .first()
        .isVisible()
        .catch(() => false);
      expect(hasAuthGate, 'unauthenticated /app/chat must show an auth gate').toBe(true);
    }
    // Either way, a hard 5xx is a fail.
    expect(response?.status() ?? 0).toBeLessThan(500);
  });
});
