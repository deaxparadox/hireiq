import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

for (const file of ['.env.local', '.env']) {
  const path = join(process.cwd(), file);
  if (!existsSync(path)) continue;

  const lines = readFileSync(path, 'utf8').split(/\r?\n/);
  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    const index = trimmed.indexOf('=');
    if (index === -1) continue;

    const key = trimmed.slice(0, index).trim();
    const value = trimmed.slice(index + 1).trim().replace(/^['"]|['"]$/g, '');
    process.env[key] ??= value;
  }
}

const required = [
  'NEXT_PUBLIC_API_URL',
  'NEXT_PUBLIC_SUPABASE_URL',
  'NEXT_PUBLIC_SUPABASE_ANON_KEY',
  'NEXT_PUBLIC_LIVEKIT_URL',
];

const missing = required.filter((key) => !process.env[key] || process.env[key]?.startsWith('your-'));

if (missing.length > 0) {
  console.error(`Missing required frontend environment variables: ${missing.join(', ')}`);
  process.exit(1);
}
