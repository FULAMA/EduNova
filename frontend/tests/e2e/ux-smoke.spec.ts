import { expect, test } from '@playwright/test';

const FRONTEND_URL =
  process.env.EDUNOVA_E2E_FRONTEND_URL ?? 'http://127.0.0.1:5178';

test.describe('EduNova UX smoke — authentification', () => {
  test('login remains usable at mobile, tablet and desktop widths', async ({ page }) => {
    for (const width of [360, 390, 768, 1366]) {
      await page.setViewportSize({ width, height: 900 });
      await page.goto(`${FRONTEND_URL}/login`, { waitUntil: 'domcontentloaded' });

      await expect(page.getByRole('heading', { name: 'Connexion' })).toBeVisible();
      await expect(page.getByLabel('Adresse e-mail')).toBeVisible();
      await expect(page.locator('input[autocomplete="current-password"]')).toBeVisible();
      const tenantDetails = page.locator('details.login-form__tenant');
      await expect(tenantDetails).not.toHaveAttribute('open');
      await tenantDetails.locator('summary').click();
      await expect(page.getByRole('textbox', { name: /Identifiant de l.établissement/ })).toBeVisible();

      const dimensions = await page.evaluate(() => ({
        viewport: document.documentElement.clientWidth,
        content: document.documentElement.scrollWidth,
      }));
      expect(
        dimensions.content,
        `Horizontal overflow at viewport width ${width}px`,
      ).toBeLessThanOrEqual(dimensions.viewport + 1);

      const submit = page.getByRole('button', { name: 'Se connecter' });
      await expect(submit).toBeVisible();
      const height = await submit.evaluate((element) => element.getBoundingClientRect().height);
      expect(height, `Submit target too small at ${width}px`).toBeGreaterThanOrEqual(44);
    }
  });

  test('password visibility control is accessible and reversible', async ({ page }) => {
    await page.goto(`${FRONTEND_URL}/login`, { waitUntil: 'domcontentloaded' });
    const password = page.locator('input[autocomplete="current-password"]');
    await password.fill('MotDePasse-E2E');

    await page.getByRole('button', { name: 'Afficher le mot de passe' }).click();
    await expect(password).toHaveAttribute('type', 'text');
    await expect(password).toHaveValue('MotDePasse-E2E');

    await page.getByRole('button', { name: 'Masquer le mot de passe' }).click();
    await expect(page.locator('input[type="password"]')).toHaveValue('MotDePasse-E2E');
  });

  test('invalid email and short password produce field-level accessible errors', async ({ page }) => {
    await page.goto(`${FRONTEND_URL}/login`, { waitUntil: 'domcontentloaded' });
    const email = page.getByLabel('Adresse e-mail');
    const password = page.locator('input[autocomplete="current-password"]');
    await email.fill('adresse-invalide');
    await email.blur();
    await password.fill('court');
    await password.blur();

    await expect(page.getByText('Adresse e-mail invalide')).toBeVisible();
    await expect(page.getByText('Le mot de passe doit contenir au moins 8 caractères')).toBeVisible();
    await expect(page.getByLabel('Adresse e-mail')).toHaveAttribute('aria-invalid', 'true');
    await expect(password).toHaveAttribute('aria-invalid', 'true');
  });
});
