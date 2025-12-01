# Quick Reference - E2E Tests

## 🚀 Quick Commands

```bash
# Install (one-time)
npm install && npx playwright install

# Run tests (choose one)
npm run test:e2e           # Headless (CI mode)
npm run test:e2e:ui        # Interactive UI (best for dev)
npm run test:e2e:headed    # Watch browser
npm run test:e2e:debug     # Step-by-step debugger

# View report
npm run test:e2e:report

# Specific test
npx playwright test -g "search displays companies"

# Specific browser
npx playwright test --project=chromium
```

## ✅ Prerequisites Checklist

- [ ] `npm install` completed
- [ ] `npx playwright install` completed
- [ ] Backend running at http://localhost:8000
- [ ] Environment variables set in `backend/.env`

## 📋 Test Suite Overview

| Test | What it does | Timeout |
|------|--------------|---------|
| `search displays companies` | Basic search → companies appear | 30s |
| `refinement updates results` | Search → refine → updated results | 30s |
| `profile driven search` | Profile → personalized results | 30s |
| `clarification interaction` | Vague query → bot asks → answer | 30s |
| `application loads` | Page loads without errors | 10s |
| `chat input functionality` | Input validation & sending | 10s |
| `company card interactions` | Hover, save, click cards | 30s |
| `prevents empty messages` | Empty input blocked | 5s |
| `handles long queries` | Long text processed | 30s |
| `handles special chars` | Special characters work | 30s |

**Total:** 10 tests, ~2 minutes runtime (headless)

## 🔧 Common Selectors

```typescript
// Chat input
page.locator('textarea').first()

// Send button
page.locator('button[aria-label*="Send"]')

// Company cards
page.locator('[class*="company"]').filter({
  has: page.locator('text=/Industry|Location/i')
})

// Bot messages
page.locator('[class*="message"]').filter({
  hasNot: page.locator('[class*="user"]')
})

// Save button
page.locator('button:has([class*="Heart"])')
```

## 🐛 Quick Debugging

```bash
# See what's happening
npm run test:e2e:headed

# Step through test
npm run test:e2e:debug

# Slow motion
npx playwright test --slow-mo=1000

# Verbose output
DEBUG=pw:api npm run test:e2e
```

## ❌ Common Issues

### Tests timeout
**Fix:** Increase timeout in test
```typescript
await expect(element).toBeVisible({ timeout: 60000 });
```

### Backend not responding
**Check:**
```bash
curl http://localhost:8000/health
```

### Port already in use
**Fix:**
```bash
lsof -ti:3000 | xargs kill -9
```

### Browser crashes
**Fix:**
```bash
npx playwright install --force
```

## 📚 Documentation

- **Full docs:** `e2e/README.md`
- **Setup guide:** `e2e/SETUP.md`
- **Test summary:** `e2e/TEST_SUMMARY.md`
- **Examples:** `e2e/examples.spec.ts`

## 🎯 Test Structure

```typescript
test.describe('Feature Name', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
  });

  test('should do something', async ({ page }) => {
    // Arrange
    const input = page.locator('textarea').first();

    // Act
    await input.fill('test');
    await input.press('Enter');

    // Assert
    await expect(page.locator('text="test"')).toBeVisible();
  });
});
```

## 🔄 CI/CD

Tests auto-run in GitHub Actions on push/PR.

**View results:**
- Check Actions tab
- Download `playwright-report` artifact

**Local CI simulation:**
```bash
CI=true npm run test:e2e
```

## 💡 Tips

- Use `test:e2e:ui` for development
- Check backend logs if tests timeout
- Add `await page.pause()` to inspect state
- Take screenshots: `await page.screenshot({ path: 'debug.png' })`
- Use `.skip` to temporarily disable tests
- Use `.only` to run single test

## 📊 Expected Performance

| Metric | Target | Current |
|--------|--------|---------|
| Test duration | <10min | 6-8min |
| Individual test | <60s | 2-30s |
| Page load | <3s | ~2s |
| Bot response | <10s | 5-8s |

## 🆘 Need Help?

1. Check `e2e/README.md` for detailed docs
2. Look at `e2e/examples.spec.ts` for patterns
3. Review `e2e/SETUP.md` for installation help
4. Check GitHub Issues for known problems

---

**Happy Testing!** 🧪
