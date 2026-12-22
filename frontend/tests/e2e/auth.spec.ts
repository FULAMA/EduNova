import { test, expect } from '@playwright/test';

const FRONTEND_URL = process.env.EDUNOVA_E2E_FRONTEND_URL ?? 'http://127.0.0.1:5178';
const API_URL = process.env.EDUNOVA_E2E_API_URL ?? 'http://127.0.0.1:8031';
const ALLOW_MUTATIONS = process.env.EDUNOVA_E2E_ALLOW_MUTATIONS === 'true';

/**
 * Les parcours qui créent un établissement ou un compte sont désactivés
 * par défaut. Pour les exécuter, utiliser exclusivement une base E2E jetable
 * et définir EDUNOVA_E2E_ALLOW_MUTATIONS=true.
 */

test.describe('EduNova Authentication E2E Tests', () => {
  test.beforeEach(async ({ page, context }) => {
    // Configurer le contexte pour ignorer les erreurs CORS
    context.setDefaultTimeout(10000);
    
    // Attendre que le frontend soit prêt
    await page.goto(FRONTEND_URL, { waitUntil: 'domcontentloaded' });
    
    // Attendre que le chargement soit terminé
    await page.waitForLoadState('networkidle');
  });

  // Test 1: Page de login accessible
  test('01 - Login page should be accessible', async ({ page }) => {
    await expect(page).toHaveURL(/login/);
    await expect(page).toHaveTitle(/EduNova/);
    
    // Vérifier la présence des champs email et password
    await expect(page.locator('input[type="email"]')).toBeVisible();
    await expect(page.locator('input[type="password"]')).toBeVisible();
    await expect(page.getByRole('link', { name: 'Accéder au portail professeur' }))
      .toHaveAttribute('href', '/app/teacher-portal');
    await expect(page.getByRole('link', { name: 'Accéder au portail parent' }))
      .toHaveAttribute('href', '/app/parent-portal');
    await expect(page.getByRole('link', { name: 'Accéder au portail élève' }))
      .toHaveAttribute('href', '/app/student-portal');
  });

  // Test 2: Navigation vers la page d'inscription
  test('02 - Should navigate to register page', async ({ page }) => {
    // Cliquer sur le lien d'inscription
    await page.click('a[href*="register"]');
    await expect(page).toHaveURL(/register/);
    
    // Vérifier les champs du formulaire d'inscription
    await expect(page.locator('input[name="school_name"]')).toBeVisible();
    await expect(page.locator('input[name="admin_name"]')).toBeVisible();
    await expect(page.locator('input[name="email"]')).toBeVisible();
    await expect(page.locator('input[name="password"]')).toBeVisible();
    await expect(page.locator('input[name="confirm_password"]')).toBeVisible();
  });

  // Test 3: Inscription d'un nouvel établissement
  test('03 - Should register a new establishment', async ({ page }) => {
    test.skip(!ALLOW_MUTATIONS, 'Requires an isolated disposable E2E database.');
    // Aller à la page d'inscription
    await page.goto(FRONTEND_URL + '/register');
    await page.waitForLoadState('networkidle');
    
    // Générer un email unique pour éviter les conflits
    const timestamp = Date.now();
    const email = `test.e2e.${timestamp}@example.com`;
    
    // Remplir le formulaire
    await page.fill('input[name="school_name"]', 'Test E2E School');
    await page.fill('input[name="admin_name"]', 'Test E2E Admin');
    await page.fill('input[name="email"]', email);
    await page.fill('input[name="password"]', 'E2EPassword123!');
    await page.fill('input[name="confirm_password"]', 'E2EPassword123!');
    
    // Vérifier la réponse métier plutôt qu'une redirection : l'écran conserve
    // volontairement le code établissement pour que l'administrateur le copie.
    const registrationResponse = page.waitForResponse((response) =>
      response.url().endsWith('/auth/register-establishment') &&
      response.request().method() === 'POST',
    );
    await page.click('button[type="submit"]');
    const response = await registrationResponse;
    expect(response.status()).toBe(201);

    const payload = await response.json() as { tenant_slug: string };
    const success = page.getByRole('status');
    await expect(success).toContainText('Inscription réussie');
    await expect(page.getByRole('code')).toHaveText(payload.tenant_slug);
    expect(payload.tenant_slug).toMatch(/^[a-z0-9]+(?:-[a-z0-9]+)*$/);
  });

  // Test 4: Connexion avec un compte valide
  test('04 - Should login with valid credentials', async ({ page }) => {
    test.skip(!ALLOW_MUTATIONS, 'Creates an establishment and account; requires an isolated disposable E2E database.');
    const timestamp = Date.now();
    const email = `test.login.${timestamp}@example.com`;

    // Créer un établissement et attendre la réponse métier.
    await page.goto(FRONTEND_URL + '/register', { waitUntil: 'domcontentloaded' });
    await page.fill('input[name="school_name"]', 'Login Test School');
    await page.fill('input[name="admin_name"]', 'Login Test Admin');
    await page.fill('input[name="email"]', email);
    await page.fill('input[name="password"]', 'LoginPassword123!');
    await page.fill('input[name="confirm_password"]', 'LoginPassword123!');

    const registrationResponse = page.waitForResponse((response) =>
      response.url().endsWith('/auth/register-establishment') &&
      response.request().method() === 'POST',
    );
    await page.click('button[type="submit"]');
    expect((await registrationResponse).status()).toBe(201);

    // Vérifier l'authentification par la réponse API, pas par un délai fixe.
    await page.goto(FRONTEND_URL + '/login', { waitUntil: 'domcontentloaded' });
    await page.locator('input[type="email"]').fill(email);
    await page.locator('input[autocomplete="current-password"]').fill('LoginPassword123!');

    const loginResponse = page.waitForResponse((response) =>
      response.url().endsWith('/auth/login') &&
      response.request().method() === 'POST',
    );
    await page.getByRole('button', { name: 'Se connecter', exact: true }).click();
    const response = await loginResponse;
    expect(response.status()).toBe(200);

    const payload = await response.json() as {
      authenticated: boolean;
      access_token: string | null;
      tenant_id: string | null;
    };
    expect(payload.authenticated).toBe(true);
    expect(payload.access_token).toBeTruthy();
    expect(payload.tenant_id).toBeTruthy();
  });

  // Test 5: Validation des champs du formulaire d'inscription
  test('05 - Register form validation', async ({ page }) => {
    await page.goto(FRONTEND_URL + '/register');
    await page.waitForLoadState('networkidle');
    
    // Essayer de soumettre un formulaire vide
    await page.click('button[type="submit"]');
    
    // Vérifier que les erreurs de validation sont affichées
    // Note: Cela dépend de l'implémentation du frontend
    await page.waitForTimeout(1000);
    
    // Vérifier qu'on est toujours sur la page d'inscription
    await expect(page).toHaveURL(/register/);
  });

  // Test 6: Gestion des erreurs de connexion
  test('06 - Login with invalid credentials', async ({ page }) => {
    test.skip(!ALLOW_MUTATIONS, 'Writes authentication-attempt state; requires an isolated disposable E2E database.');
    await page.goto(FRONTEND_URL + '/login');
    await page.waitForLoadState('networkidle');
    
    // Essayer avec un email invalide
    await page.fill('input[type="email"]', 'invalid@example.com');
    await page.fill('input[type="password"]', 'wrongpassword');
    
    await page.click('button[type="submit"]');
    
    // Attendre l'affichage de l'erreur
    await page.waitForTimeout(1000);
    
    // Vérifier qu'on est toujours sur la page de login
    await expect(page).toHaveURL(/login/);
    
    // Vérifier le message d'erreur (optionnel)
    // await expect(page.locator('.error')).toBeVisible();
  });
});

test.describe('EduNova Connection Tests', () => {
  test('07 - Should verify backend connection', async ({ request }) => {
    // Tester la connexion directe au backend
    const response = await request.get(API_URL + '/health');
    
    expect(response.ok()).toBeTruthy();
    expect(response.status()).toBe(200);
    
    const data = await response.json();
    expect(data.status).toBe('ok');
  });
  
  test('08 - Should verify CORS headers', async ({ request }) => {
    // Tester les headers CORS
    const response = await request.get(API_URL + '/health', {
      headers: {
        'Origin': FRONTEND_URL
      }
    });
    
    expect(response.ok()).toBeTruthy();
    
    // Vérifier les headers CORS
    const access_control_origin = response.headers()['access-control-allow-origin'];
    expect(access_control_origin).toContain(FRONTEND_URL);
  });
});
