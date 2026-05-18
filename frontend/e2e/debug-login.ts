// Quick debug script — run with: npx tsx e2e/debug-login.ts
import { chromium } from '@playwright/test';

const BASE_URL = 'http://localhost:3000';

(async () => {
  const browser = await chromium.launch({ headless: false, slowMo: 500 });
  const page = await browser.newPage();

  const errors: string[] = [];
  const responses: { url: string; status: number }[] = [];

  page.on('console', msg => {
    if (msg.type() === 'error') {
      console.log('CONSOLE ERROR:', msg.text());
      errors.push(msg.text());
    }
  });
  page.on('response', r => {
    if (!r.url().includes('_next') && !r.url().includes('favicon')) {
      responses.push({ url: r.url(), status: r.status() });
      if (r.status() >= 400) console.log(`HTTP ${r.status()} ${r.url()}`);
    }
  });

  console.log('Navigating to login...');
  await page.goto(`${BASE_URL}/auth/login`);
  await page.waitForLoadState('networkidle');

  console.log('Page URL:', page.url());
  console.log('Title:', await page.title());

  // Find the email input
  const emailInput = await page.$('input[type="email"]');
  const passwordInput = await page.$('input[type="password"]');
  console.log('Email input found:', !!emailInput);
  console.log('Password input found:', !!passwordInput);

  if (emailInput && passwordInput) {
    console.log('Filling credentials...');
    await page.fill('input[type="email"]', 'akirauser001@mailinator.com');
    await page.fill('input[type="password"]', 'qwe123QWE');

    console.log('Clicking submit...');
    await page.click('button[type="submit"]');

    // Wait and observe
    await page.waitForTimeout(5000);
    console.log('URL after submit:', page.url());

    const errorMsg = await page.$('[class*="error"], [class*="Error"], [role="alert"]');
    if (errorMsg) {
      console.log('Error message:', await errorMsg.textContent());
    }

    await page.screenshot({ path: '/tmp/login-result.png' });
    console.log('Screenshot saved to /tmp/login-result.png');
  }

  await browser.close();
})();
