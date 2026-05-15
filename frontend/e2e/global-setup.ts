import { chromium, FullConfig } from '@playwright/test';
import { fileURLToPath } from 'url';
import { dirname, join } from 'path';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const AUTH_FILE = join(__dirname, 'fixtures/auth.json');

const SUPABASE_URL = 'https://ubvemwclulrhayyaxmnk.supabase.co';
const SUPABASE_ANON_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVidmVtd2NsdWxyaGF5eWF4bW5rIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NDYwMTE0ODIsImV4cCI6MjA2MTU4NzQ4Mn0.yT7wIwPUFH0DUGEAimxOgrkK1B41dcvG1Z-vDrcgItU';
const BACKEND_URL = 'http://localhost:8024';

export const TEST_EMAIL = 'akirauser001@mailinator.com';
export const TEST_PASSWORD = 'qwe123QWE';

export default async function globalSetup(_config: FullConfig) {
  // Step 1: Get Supabase JWT directly via REST API (no UI form, no race condition)
  const authResp = await fetch(
    `${SUPABASE_URL}/auth/v1/token?grant_type=password`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'apikey': SUPABASE_ANON_KEY,
      },
      body: JSON.stringify({ email: TEST_EMAIL, password: TEST_PASSWORD }),
    }
  );

  if (!authResp.ok) {
    const body = await authResp.text();
    throw new Error(`Supabase login failed (${authResp.status}): ${body}`);
  }

  const { access_token } = await authResp.json() as { access_token: string };
  console.log('✅ Supabase login succeeded');

  // Step 2: Sync backend session cookie
  const browser = await chromium.launch();
  const context = await browser.newContext();
  const page = await context.newPage();

  // Navigate to app first so cookies are set on the right origin
  await page.goto('http://localhost:3000');
  await page.waitForLoadState('domcontentloaded');

  const syncResp = await page.evaluate(
    async ({ token, backendUrl }: { token: string; backendUrl: string }) => {
      const r = await fetch(`${backendUrl}/apiv1/auth/session`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ supabase_jwt: token }),
      });
      return { status: r.status, ok: r.ok };
    },
    { token: access_token, backendUrl: BACKEND_URL }
  );

  if (!syncResp.ok) {
    throw new Error(`Backend session sync failed (${syncResp.status})`);
  }
  console.log('✅ Backend session cookie synced');

  // Step 3: Also store Supabase session in localStorage so the frontend picks it up
  await page.evaluate(
    ({ url, anonKey, token }: { url: string; anonKey: string; token: string }) => {
      // Supabase stores session under this key pattern
      const key = `sb-${url.split('//')[1].split('.')[0]}-auth-token`;
      // Minimal session object — frontend will refresh if needed
      localStorage.setItem(key, JSON.stringify({ access_token: token }));
    },
    { url: SUPABASE_URL, anonKey: SUPABASE_ANON_KEY, token: access_token }
  );

  await context.storageState({ path: AUTH_FILE });
  await browser.close();

  console.log(`✅ Auth fixture saved → ${AUTH_FILE}`);
}
