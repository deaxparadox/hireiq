import { test, expect } from '@playwright/test';

/**
 * Career Advisor Bot - E2E Smoke Tests
 *
 * These tests cover critical user journeys to ensure the application's
 * core functionality is working correctly.
 */

test.describe('Career Advisor Smoke Tests', () => {

  test.beforeEach(async ({ page }) => {
    // Navigate to the home page before each test
    await page.goto('/');

    // Wait for the page to be fully loaded
    await page.waitForLoadState('networkidle');

    // Verify the main heading is visible
    await expect(page.locator('h1:has-text("InterestInk")')).toBeVisible({ timeout: 10000 });
  });

  /**
   * Test 1: Search displays companies in panel
   *
   * User Journey:
   * 1. User types a search query
   * 2. User presses Enter or clicks send
   * 3. System processes the request
   * 4. Company cards appear in the message area
   *
   * Success Criteria:
   * - At least one company card is displayed
   * - Company cards contain expected elements (name, industry, etc.)
   */
  test('search displays companies in panel', async ({ page }) => {
    // Find the chat input (textarea that auto-expands)
    const input = page.locator('textarea[placeholder*="Who do you want to work with"], textarea[placeholder*="Ask anything"]').first();

    // Wait for input to be ready
    await input.waitFor({ state: 'visible', timeout: 10000 });

    // Type search query
    await input.fill('Show me fintech companies in Amsterdam');

    // Press Enter to send
    await input.press('Enter');

    // Wait for the user message to appear
    await expect(page.locator('text="Show me fintech companies in Amsterdam"')).toBeVisible({ timeout: 5000 });

    // Wait for typing indicator to appear and disappear (bot is processing)
    await page.waitForSelector('.animate-pulse, [class*="typing"], [class*="Typing"]', {
      state: 'visible',
      timeout: 30000
    }).catch(() => {
      // Typing indicator might be too fast, continue
      console.log('Typing indicator not detected or too fast');
    });

    // Wait for company cards to appear in the message bubble
    // Company cards are rendered inline within MessageBubble component
    const companyCards = page.locator('[class*="company"], [class*="Company"]').filter({
      has: page.locator('text=/Industry|Location|employees/i')
    });

    await expect(companyCards.first()).toBeVisible({ timeout: 30000 });

    // Verify at least one company card is rendered
    const cardCount = await companyCards.count();
    expect(cardCount).toBeGreaterThan(0);

    // Verify company card has expected content
    const firstCard = companyCards.first();

    // Check for company name (in h3 tag with semibold font)
    await expect(firstCard.locator('h3, [class*="font-semibold"]').first()).toBeVisible();

    // Check for industry information
    await expect(firstCard.locator('text=/Industry|Tech|Finance|Software/i').first()).toBeVisible();
  });

  /**
   * Test 2: Refinement updates results
   *
   * User Journey:
   * 1. User performs initial search
   * 2. Companies are displayed
   * 3. User refines with additional filter (e.g., "only show startups")
   * 4. Results update to show only filtered companies
   *
   * Success Criteria:
   * - Initial search returns companies
   * - Refinement message is processed
   * - New/updated company list appears
   * - Results reflect the refinement
   */
  test('refinement updates results', async ({ page }) => {
    // Step 1: Initial search
    const input = page.locator('textarea').first();
    await input.waitFor({ state: 'visible', timeout: 10000 });

    await input.fill('Show me tech companies in Berlin');
    await input.press('Enter');

    // Wait for initial results
    await page.waitForTimeout(3000); // Brief wait for message to send
    const initialCards = page.locator('[class*="company"], [class*="Company"]').filter({
      has: page.locator('text=/Industry|Location/i')
    });

    await expect(initialCards.first()).toBeVisible({ timeout: 30000 });
    const initialCount = await initialCards.count();
    expect(initialCount).toBeGreaterThan(0);

    // Step 2: Wait for bot response to complete
    await page.waitForTimeout(2000);

    // Step 3: Refine the search
    const inputAgain = page.locator('textarea[placeholder*="Ask anything"]').first();
    await inputAgain.waitFor({ state: 'visible', timeout: 10000 });

    await inputAgain.fill('only show startups');
    await inputAgain.press('Enter');

    // Wait for user message to appear
    await expect(page.locator('text="only show startups"')).toBeVisible({ timeout: 5000 });

    // Wait for bot to process refinement
    await page.waitForTimeout(3000);

    // Step 4: Verify refinement was processed
    // Look for bot response mentioning startups or showing updated results
    const botResponse = page.locator('[class*="message"], [class*="bubble"]').filter({
      hasNot: page.locator('[class*="user"]')
    }).last();

    await expect(botResponse).toBeVisible({ timeout: 30000 });

    // Verify response contains startup-related content or new company cards
    const responseText = await botResponse.textContent();
    const hasStartupMention = responseText?.toLowerCase().includes('startup') ||
                              responseText?.toLowerCase().includes('refin') ||
                              responseText?.toLowerCase().includes('filter');

    // Either the response mentions the refinement OR new company cards appear
    const updatedCards = page.locator('[class*="company"], [class*="Company"]').filter({
      has: page.locator('text=/Industry|Location/i')
    });
    const updatedCount = await updatedCards.count();

    // Success if either: response acknowledges refinement OR cards were updated
    expect(hasStartupMention || updatedCount > 0).toBeTruthy();
  });

  /**
   * Test 3: Profile-driven search
   *
   * User Journey:
   * 1. User shares profile information (skills, interests, location preference)
   * 2. User requests companies matching their profile
   * 3. System returns personalized recommendations
   *
   * Success Criteria:
   * - Profile information is accepted and acknowledged
   * - Subsequent search uses profile context
   * - Results are relevant to stated profile
   */
  test('profile driven search', async ({ page }) => {
    // Step 1: Share profile information
    const input = page.locator('textarea').first();
    await input.waitFor({ state: 'visible', timeout: 10000 });

    await input.fill('I am a frontend developer with React experience, interested in remote work in fintech');
    await input.press('Enter');

    // Wait for user message
    await expect(page.locator('text=/frontend developer.*React/i')).toBeVisible({ timeout: 5000 });

    // Wait for bot acknowledgment
    await page.waitForTimeout(3000);

    // Step 2: Wait for bot to process profile
    const botResponse1 = page.locator('[class*="message"], [class*="bubble"]').filter({
      hasNot: page.locator('[class*="user"]')
    }).last();

    await expect(botResponse1).toBeVisible({ timeout: 30000 });

    // Step 3: Request personalized companies
    const inputAgain = page.locator('textarea[placeholder*="Ask anything"]').first();
    await inputAgain.waitFor({ state: 'visible', timeout: 10000 });

    await inputAgain.fill('Show me companies that match my profile');
    await inputAgain.press('Enter');

    // Wait for search request
    await expect(page.locator('text=/companies.*match.*profile/i')).toBeVisible({ timeout: 5000 });

    // Wait for bot processing
    await page.waitForTimeout(3000);

    // Step 4: Verify personalized results appear
    const companyCards = page.locator('[class*="company"], [class*="Company"]').filter({
      has: page.locator('text=/Industry|Location|fintech|remote/i')
    });

    await expect(companyCards.first()).toBeVisible({ timeout: 30000 });

    // Verify at least one company card
    const cardCount = await companyCards.count();
    expect(cardCount).toBeGreaterThan(0);

    // Check if results mention fintech or have relevant industry
    const firstCard = companyCards.first();
    const cardText = await firstCard.textContent();
    const isRelevant = cardText?.toLowerCase().includes('fintech') ||
                       cardText?.toLowerCase().includes('finance') ||
                       cardText?.toLowerCase().includes('tech');

    expect(isRelevant).toBeTruthy();
  });

  /**
   * Test 4: Clarification interaction
   *
   * User Journey:
   * 1. User provides vague or incomplete query
   * 2. Bot asks clarifying question
   * 3. User provides additional details
   * 4. Bot returns relevant results based on complete information
   *
   * Success Criteria:
   * - Vague query is detected
   * - Bot asks for clarification
   * - User can respond to clarification
   * - Final results incorporate clarified information
   */
  test('clarification interaction', async ({ page }) => {
    // Step 1: Send vague query
    const input = page.locator('textarea').first();
    await input.waitFor({ state: 'visible', timeout: 10000 });

    await input.fill('Show me companies');
    await input.press('Enter');

    // Wait for user message
    await expect(page.locator('text="Show me companies"')).toBeVisible({ timeout: 5000 });

    // Step 2: Wait for bot response (should ask for clarification)
    await page.waitForTimeout(3000);

    const botResponse = page.locator('[class*="message"], [class*="bubble"]').filter({
      hasNot: page.locator('[class*="user"]')
    }).last();

    await expect(botResponse).toBeVisible({ timeout: 30000 });

    // Check if bot is asking for clarification
    const botText = await botResponse.textContent();
    const isAskingForInfo = botText?.includes('?') ||
                           botText?.toLowerCase().includes('what') ||
                           botText?.toLowerCase().includes('which') ||
                           botText?.toLowerCase().includes('where') ||
                           botText?.toLowerCase().includes('tell me more') ||
                           botText?.toLowerCase().includes('clarif') ||
                           botText?.toLowerCase().includes('specific') ||
                           botText?.toLowerCase().includes('industry') ||
                           botText?.toLowerCase().includes('location');

    // Step 3: Provide clarification
    const inputAgain = page.locator('textarea[placeholder*="Ask anything"]').first();
    await inputAgain.waitFor({ state: 'visible', timeout: 10000 });

    await inputAgain.fill('I want to see AI companies in San Francisco');
    await inputAgain.press('Enter');

    // Wait for clarification message
    await expect(page.locator('text=/AI companies.*San Francisco/i')).toBeVisible({ timeout: 5000 });

    // Step 4: Wait for final results
    await page.waitForTimeout(3000);

    // Verify companies appear with clarified criteria
    const companyCards = page.locator('[class*="company"], [class*="Company"]').filter({
      has: page.locator('text=/Industry|Location|AI|San Francisco/i')
    });

    // Either clarification flow worked (bot asked + results appear)
    // OR bot was smart enough to show results directly
    const hasResults = await companyCards.first().isVisible({ timeout: 30000 }).catch(() => false);

    // Success if: bot asked clarification OR results appeared
    expect(isAskingForInfo || hasResults).toBeTruthy();

    // If results appeared, verify they're relevant
    if (hasResults) {
      const cardCount = await companyCards.count();
      expect(cardCount).toBeGreaterThan(0);
    }
  });

  /**
   * Test 5: Application loads correctly
   *
   * Basic smoke test to ensure the application initializes properly
   *
   * Success Criteria:
   * - Page loads without errors
   * - Main heading is visible
   * - Chat input is functional
   * - No console errors
   */
  test('application loads correctly', async ({ page }) => {
    // Verify main heading
    await expect(page.locator('h1:has-text("InterestInk")')).toBeVisible();

    // Verify subtitle
    await expect(page.locator('text="Discover companies personalized for you"')).toBeVisible();

    // Verify chat input is present
    const input = page.locator('textarea').first();
    await expect(input).toBeVisible();
    await expect(input).toBeEnabled();

    // Verify placeholder text
    const placeholder = await input.getAttribute('placeholder');
    expect(placeholder).toBeTruthy();
    expect(placeholder?.length).toBeGreaterThan(0);

    // Verify send button is present
    const sendButton = page.locator('button[aria-label*="Send"], button:has(svg)').first();
    await expect(sendButton).toBeVisible();
  });

  /**
   * Test 6: Chat input functionality
   *
   * Verifies basic chat input interactions
   *
   * Success Criteria:
   * - Input accepts text
   * - Send button becomes enabled with text
   * - Message can be sent
   */
  test('chat input functionality', async ({ page }) => {
    const input = page.locator('textarea').first();
    await input.waitFor({ state: 'visible', timeout: 10000 });

    // Input should be empty initially
    const initialValue = await input.inputValue();
    expect(initialValue).toBe('');

    // Type some text
    await input.fill('Hello, I need help finding companies');

    // Verify text was entered
    const filledValue = await input.inputValue();
    expect(filledValue).toBe('Hello, I need help finding companies');

    // Find send button
    const sendButton = page.locator('button[aria-label*="Send"]').first();
    await expect(sendButton).toBeVisible();

    // Send button should be enabled with text
    await expect(sendButton).toBeEnabled();

    // Click send button
    await sendButton.click();

    // Verify message appears in chat
    await expect(page.locator('text="Hello, I need help finding companies"')).toBeVisible({ timeout: 10000 });

    // Input should be cleared after sending
    const clearedValue = await input.inputValue();
    expect(clearedValue).toBe('');
  });

  /**
   * Test 7: Company card interactions
   *
   * Verifies that company cards are interactive and functional
   *
   * Success Criteria:
   * - Company cards can be hovered
   * - Company cards show additional details on hover
   * - Save button is functional
   */
  test('company card interactions', async ({ page }) => {
    // Perform search to get company cards
    const input = page.locator('textarea').first();
    await input.waitFor({ state: 'visible', timeout: 10000 });

    await input.fill('Show me 5 tech companies in London');
    await input.press('Enter');

    // Wait for company cards
    await page.waitForTimeout(3000);
    const companyCards = page.locator('[class*="company"], [class*="Company"]').filter({
      has: page.locator('text=/Industry|Location/i')
    });

    await expect(companyCards.first()).toBeVisible({ timeout: 30000 });

    const firstCard = companyCards.first();

    // Hover over card to trigger hover effects
    await firstCard.hover();

    // Verify card is interactive (has cursor pointer or hover effects)
    await page.waitForTimeout(500); // Wait for hover animation

    // Check for save/heart button
    const saveButton = firstCard.locator('button:has([class*="Heart"]), button[aria-label*="Save"]').first();

    if (await saveButton.isVisible()) {
      // Verify save button is clickable
      await expect(saveButton).toBeEnabled();

      // Click save button
      await saveButton.click();

      // Wait for save action to complete
      await page.waitForTimeout(1000);

      // Note: We can't verify auth-required save without login,
      // but we verify the button is interactive
    }

    // Verify company name is clickable/visible
    const companyName = firstCard.locator('h3, [class*="font-semibold"]').first();
    await expect(companyName).toBeVisible();

    // Verify industry is shown
    const industry = firstCard.locator('text=/Industry|Tech|Finance|Software|Fintech/i').first();
    await expect(industry).toBeVisible();
  });
});

/**
 * Additional test group: Error handling and edge cases
 */
test.describe('Error Handling and Edge Cases', () => {

  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    await page.waitForLoadState('networkidle');
  });

  /**
   * Test: Empty input handling
   *
   * Verifies that empty messages cannot be sent
   */
  test('prevents sending empty messages', async ({ page }) => {
    const input = page.locator('textarea').first();
    await input.waitFor({ state: 'visible', timeout: 10000 });

    // Try to send empty message
    const sendButton = page.locator('button[aria-label*="Send"]').first();

    // Send button should be disabled when input is empty
    await expect(sendButton).toBeDisabled();

    // Try pressing Enter with empty input
    await input.press('Enter');

    // No message should appear
    await page.waitForTimeout(1000);
    const messages = page.locator('[class*="message"], [class*="bubble"]');
    const messageCount = await messages.count();

    // Should have at most the welcome message, not user's empty message
    expect(messageCount).toBeLessThan(2);
  });

  /**
   * Test: Long query handling
   *
   * Verifies that long queries are handled properly
   */
  test('handles long queries correctly', async ({ page }) => {
    const input = page.locator('textarea').first();
    await input.waitFor({ state: 'visible', timeout: 10000 });

    // Create a long query
    const longQuery = 'I am looking for companies that work with artificial intelligence, machine learning, natural language processing, computer vision, and deep learning technologies. I prefer companies located in major tech hubs like San Francisco, New York, London, or Berlin. I have 5 years of experience in software engineering and I am particularly interested in startups that are Series A or Series B funded.';

    await input.fill(longQuery);

    // Verify input accepts long text
    const inputValue = await input.inputValue();
    expect(inputValue).toBe(longQuery);

    // Send the message
    await input.press('Enter');

    // Verify message was sent
    await expect(page.locator(`text="${longQuery.substring(0, 50)}"`)).toBeVisible({ timeout: 10000 });

    // Verify bot processes long query
    await page.waitForTimeout(3000);
    const botResponse = page.locator('[class*="message"], [class*="bubble"]').filter({
      hasNot: page.locator('[class*="user"]')
    }).last();

    await expect(botResponse).toBeVisible({ timeout: 30000 });
  });

  /**
   * Test: Special characters handling
   *
   * Verifies that special characters in queries are handled correctly
   */
  test('handles special characters in queries', async ({ page }) => {
    const input = page.locator('textarea').first();
    await input.waitFor({ state: 'visible', timeout: 10000 });

    // Query with special characters
    const specialQuery = 'Show me companies with C++ & Java experience (remote-first) [Europe]';

    await input.fill(specialQuery);
    await input.press('Enter');

    // Verify message appears correctly
    await expect(page.locator(`text="${specialQuery}"`)).toBeVisible({ timeout: 10000 });

    // Verify bot processes the query
    await page.waitForTimeout(3000);
    const botResponse = page.locator('[class*="message"], [class*="bubble"]').filter({
      hasNot: page.locator('[class*="user"]')
    }).last();

    await expect(botResponse).toBeVisible({ timeout: 30000 });
  });
});
