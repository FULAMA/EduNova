import { expect, request, test, type APIRequestContext, type Page } from '@playwright/test'

const API_URL = process.env.EDUNOVA_E2E_API_URL ?? 'http://127.0.0.1:8031'
const TENANT_SLUG = process.env.EDUNOVA_E2E_TENANT_SLUG ?? ''
const OTHER_TENANT_SLUG = process.env.EDUNOVA_E2E_OTHER_TENANT_SLUG ?? ''
const PASSWORD = process.env.EDUNOVA_E2E_PASSWORD ?? ''
const ADMIN_EMAIL = process.env.EDUNOVA_E2E_ADMIN_EMAIL ?? ''
const DIRECTION_EMAIL = process.env.EDUNOVA_E2E_DIRECTION_EMAIL ?? ''
const SECRETARIAT_EMAIL = process.env.EDUNOVA_E2E_SECRETARIAT_EMAIL ?? ''
const TEACHER_EMAIL = process.env.EDUNOVA_E2E_TEACHER_EMAIL ?? ''
const OTHER_ADMIN_EMAIL = process.env.EDUNOVA_E2E_OTHER_ADMIN_EMAIL ?? ''
const YEAR_LABEL = '2026-2027'
const CLASS_NAME = `Bplus E2E ${Date.now().toString().slice(-6)}`
const DOCUMENT_CATEGORY = `Acte E2E ${Date.now().toString().slice(-6)}`

type LoginResult = { access_token: string; authenticated: boolean }
type Session = { accessToken: string }

let api: APIRequestContext
let academicYearId = ''
let academicClassId = ''

async function loginApi(email: string, tenantSlug = TENANT_SLUG): Promise<string> {
  const response = await api.post('/auth/login', {
    data: { email, password: PASSWORD, tenant_identifier: tenantSlug },
  })
  expect(response.status(), await response.text()).toBe(200)
  const result = await response.json() as LoginResult
  expect(result.authenticated).toBe(true)
  return result.access_token
}

async function loginPage(page: Page, email: string, tenantSlug = TENANT_SLUG) {
  await page.goto('/login', { waitUntil: 'domcontentloaded' })
  await page.getByLabel('Adresse e-mail').fill(email)
  await page.locator('input[autocomplete="current-password"]').fill(PASSWORD)
  const tenantDetails = page.locator('details.login-form__tenant')
  if (!(await tenantDetails.getAttribute('open'))) {
    await tenantDetails.locator('summary').click()
  }
  await page.getByLabel('Identifiant de l’établissement').fill(tenantSlug)
  await page.getByRole('button', { name: 'Se connecter', exact: true }).click()
  await expect(page).toHaveURL(/\/app(?:\/.*)?$/)
  const skipGuide = page.getByRole('button', { name: 'Passer', exact: true })
  await skipGuide.waitFor({ state: 'visible', timeout: 2_000 }).catch(() => undefined)
  if (await skipGuide.isVisible()) {
    await page.keyboard.press('Escape')
    await expect(skipGuide).toHaveCount(0)
  }
}

async function accessToken(page: Page): Promise<string> {
  const rawSession = await page.evaluate(() => sessionStorage.getItem('edunova.auth.session'))
  expect(rawSession).not.toBeNull()
  return (JSON.parse(rawSession ?? '{}') as Session).accessToken
}

async function createCandidate(page: Page, firstName: string): Promise<string> {
  await page.getByLabel(/^Prénom/).fill(firstName)
  await page.getByLabel('Nom *', { exact: true }).fill('Kanku')
  const candidateForm = page.locator('.admissions__candidate-form')
  await candidateForm.getByRole('combobox').nth(0).selectOption({ label: YEAR_LABEL })
  await candidateForm.getByRole('combobox').nth(1).selectOption({ label: CLASS_NAME })
  await page.getByLabel(/^Nom du tuteur/).fill('Parent E2E')
  const createResponse = page.waitForResponse((response) =>
    response.url().endsWith('/admissions/applications')
    && response.request().method() === 'POST'
    && response.status() === 201,
  )
  await page.getByRole('button', { name: 'Enregistrer et transmettre' }).click()
  const application = await (await createResponse).json() as { id: string }
  await expect(page.getByRole('status')).toContainText('Candidature transmise')
  return application.id
}

async function selectCandidate(page: Page, firstName: string) {
  await page.locator('.admissions__list-item').filter({ hasText: firstName }).click()
}

test.describe.configure({ mode: 'serial' })

test.beforeAll(async () => {
  if (!TENANT_SLUG || !OTHER_TENANT_SLUG || !PASSWORD || !ADMIN_EMAIL
    || !DIRECTION_EMAIL || !SECRETARIAT_EMAIL || !TEACHER_EMAIL || !OTHER_ADMIN_EMAIL) {
    throw new Error('The isolated admissions E2E account environment is incomplete.')
  }

  api = await request.newContext({ baseURL: API_URL })
  const adminToken = await loginApi(ADMIN_EMAIL)
  const headers = { Authorization: `Bearer ${adminToken}` }
  const yearsResponse = await api.get('/academic-years', { headers })
  expect(yearsResponse.status()).toBe(200)
  const years = await yearsResponse.json() as Array<{
    id: string; label: string; status: string
  }>
  let year = years.find((item) => item.label === YEAR_LABEL)
  if (!year) {
    const created = await api.post('/academic-years', {
      headers,
      data: {
        label: YEAR_LABEL, start_date: '2026-09-01', end_date: '2027-06-30',
      },
    })
    expect(created.status(), await created.text()).toBe(201)
    year = await created.json() as typeof year
  }
  if (!year) throw new Error('The E2E school year was not created.')
  academicYearId = year.id
  if (year.status !== 'ACTIVE') {
    const activation = await api.post(`/academic-years/${academicYearId}/activate`, { headers })
    expect(activation.status(), await activation.text()).toBe(200)
  }

  const createdClass = await api.post('/classes', {
    headers,
    data: { name: CLASS_NAME },
  })
  expect(createdClass.status(), await createdClass.text()).toBe(201)
  academicClassId = (await createdClass.json() as { id: string }).id
})

test.afterAll(async () => {
  await api?.dispose()
})

test('ADMIN configures admissions; SECRETARIAT reviews documents; DIRECTION accepts and converts in the browser', async ({ browser, page }) => {
  const browserErrors: string[] = []
  page.on('pageerror', (error) => browserErrors.push(error.message))
  page.on('console', (message) => {
    if (message.type() === 'error') browserErrors.push(message.text())
  })
  page.on('dialog', (dialog) => void dialog.accept())

  await loginPage(page, ADMIN_EMAIL)
  const adminToken = await accessToken(page)
  await page.goto('/app/admissions', { waitUntil: 'domcontentloaded' })
  await expect(page.getByRole('heading', { name: 'Candidatures' })).toBeVisible()

  const setup = page.locator('details.admissions__setup')
  await expect(setup).toContainText(/Version/)
  if (!(await setup.evaluate((element) => (element as HTMLDetailsElement).open))) {
    await setup.locator('summary').click()
  }
  const yearGroup = page.getByRole('group', { name: 'Années scolaires autorisées' })
  const yearCheck = yearGroup.getByLabel(YEAR_LABEL)
  if (!(await yearCheck.isChecked())) await yearCheck.check()
  const classGroup = page.getByRole('group', { name: 'Classes ouvertes aux candidatures' })
  const classCheck = classGroup.getByLabel(CLASS_NAME)
  if (!(await classCheck.isChecked())) await classCheck.check()
  const requiredFields = page.getByRole('group', { name: 'Informations à demander' })
  const guardianCheck = requiredFields.getByLabel('Nom du tuteur')
  if (!(await guardianCheck.isChecked())) await guardianCheck.check()

  await page.getByLabel('Nouvelle pièce').fill(DOCUMENT_CATEGORY)
  await page.getByRole('button', { name: 'Ajouter cette pièce' }).click()
  const documentRule = page.locator('.admissions__rule').filter({ hasText: DOCUMENT_CATEGORY })
  await expect(documentRule).toBeVisible()
  const requiredDocument = documentRule.getByRole('checkbox', { name: 'Obligatoire' })
  if (await requiredDocument.isChecked()) await requiredDocument.uncheck()
  await page.getByLabel('Délai pour un complément').fill('7')
  await page.getByRole('button', { name: 'Enregistrer les règles' }).click()
  await expect(page.getByRole('status')).toContainText('Règles d’admission enregistrées')

  const firstName = `Nominal${Date.now().toString().slice(-5)}`
  const secretaryPage = await browser.newPage()
  secretaryPage.on('dialog', (dialog) => void dialog.accept())
  await loginPage(secretaryPage, SECRETARIAT_EMAIL)
  await secretaryPage.goto('/app/admissions', { waitUntil: 'domcontentloaded' })
  await expect(secretaryPage.getByRole('heading', { name: 'Candidatures' })).toBeVisible()
  const applicationId = await createCandidate(secretaryPage, firstName)
  await secretaryPage.getByLabel('Catégorie de pièce').selectOption({ label: DOCUMENT_CATEGORY })
  await secretaryPage.locator('#admission-file').setInputFiles({
    name: 'acte-e2e.pdf', mimeType: 'application/pdf',
    buffer: Buffer.from('%PDF-1.4\nEduNova isolated browser test'),
  })
  await expect(secretaryPage.getByRole('status')).toContainText('Pièce déposée dans le dossier privé')
  await expect(secretaryPage.getByText('À vérifier', { exact: true })).toBeVisible()
  await secretaryPage.getByRole('button', { name: 'Vérifier', exact: true }).click()
  await expect(secretaryPage.getByRole('status')).toContainText('Pièce vérifiée')
  await secretaryPage.getByRole('button', { name: 'Commencer l’examen' }).click()
  await expect(secretaryPage.getByRole('status')).toContainText('Examen commencé')
  await secretaryPage.getByRole('button', { name: 'Vérifier le dossier complet' }).click()
  await expect(secretaryPage.getByRole('status')).toContainText('Dossier préparé pour décision')

  const directionPage = await browser.newPage()
  directionPage.on('dialog', (dialog) => void dialog.accept())
  await loginPage(directionPage, DIRECTION_EMAIL)
  await directionPage.goto('/app/admissions', { waitUntil: 'domcontentloaded' })
  await selectCandidate(directionPage, firstName)
  await directionPage.getByLabel('Motif de décision *').fill('Dossier complet, vérifié pendant le test isolé.')
  await directionPage.getByRole('button', { name: 'Accepter', exact: true }).click()
  await expect(directionPage.getByRole('status')).toContainText('Candidature acceptée')
  await directionPage.getByLabel('Motif de création d’un nouveau dossier élève *')
    .fill('Vérification des homonymes effectuée dans le test isolé.')
  await directionPage.getByRole('button', {
    name: 'Confirmer qu’il s’agit d’un nouvel élève',
  }).click()
  await expect(directionPage.getByRole('status')).toContainText('Création d’un nouveau dossier confirmée')
  await directionPage.getByRole('button', {
    name: 'Créer l’élève et son inscription',
  }).click()
  await expect(directionPage.getByRole('status')).toContainText('Conversion terminée')
  await expect(directionPage.getByText(/Dossier élève créé : l’inscription et l’affectation/))
    .toBeVisible()

  const directionToken = await accessToken(directionPage)
  const persistedResponse = await api.get(`/admissions/applications/${applicationId}`, {
    headers: { Authorization: `Bearer ${directionToken}` },
  })
  expect(persistedResponse.status()).toBe(200)
  const persisted = await persistedResponse.json() as {
    converted_at: string | null
    converted_student_id: string | null
    converted_enrollment_id: string | null
    converted_assignment_id: string | null
  }
  expect(persisted.converted_at).toBeTruthy()
  expect(persisted.converted_student_id).toBeTruthy()
  expect(persisted.converted_enrollment_id).toBeTruthy()
  expect(persisted.converted_assignment_id).toBeTruthy()

  await directionPage.reload({ waitUntil: 'domcontentloaded' })
  await expect(directionPage.getByText(/Dossier élève créé : l’inscription et l’affectation/))
    .toBeVisible()
  await expect(directionPage.getByText('CONVERTED', { exact: true })).toBeVisible()
  expect(browserErrors).toEqual([])

  await secretaryPage.close()
  await directionPage.close()
  expect(adminToken).toBeTruthy()
  expect(academicYearId).toBeTruthy()
  expect(academicClassId).toBeTruthy()
})

test('browser covers complement, refusal, cancellation, access denial, tenant isolation, stale version, and a controlled API outage', async ({ browser, page }) => {
  page.on('dialog', (dialog) => void dialog.accept())
  await loginPage(page, SECRETARIAT_EMAIL)
  await page.goto('/app/admissions', { waitUntil: 'domcontentloaded' })

  const complementName = `Complement${Date.now().toString().slice(-5)}`
  const complementId = await createCandidate(page, complementName)
  await page.getByRole('button', { name: 'Commencer l’examen' }).click()
  await page.getByLabel('Information manquante').fill('Confirmer une information familiale.')
  await page.getByRole('button', { name: 'Demander un complément' }).click()
  await expect(page.getByRole('status')).toContainText('Complément demandé')
  await expect(page.getByRole('region', { name: 'Détail de la candidature' })
    .getByText('Complément demandé', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Reprendre l’examen' }).click()
  await expect(page.getByRole('status')).toContainText('L’examen a repris')

  const refusalName = `Refus${Date.now().toString().slice(-5)}`
  const refusalId = await createCandidate(page, refusalName)
  await page.getByRole('button', { name: 'Commencer l’examen' }).click()
  await page.getByRole('button', { name: 'Vérifier le dossier complet' }).click()
  const directionPage = await browser.newPage()
  directionPage.on('dialog', (dialog) => void dialog.accept())
  await loginPage(directionPage, DIRECTION_EMAIL)
  await directionPage.goto('/app/admissions', { waitUntil: 'domcontentloaded' })
  await selectCandidate(directionPage, refusalName)
  await directionPage.getByLabel('Motif de décision *').fill('Critère requis non satisfait dans ce scénario E2E.')
  await directionPage.getByRole('button', { name: 'Refuser', exact: true }).click()
  await expect(directionPage.getByRole('status')).toContainText('Candidature refusée')
  const directionToken = await accessToken(directionPage)
  const refusedConversion = await api.post(`/admissions/applications/${refusalId}/convert`, {
    headers: { Authorization: `Bearer ${directionToken}` },
    data: { version: (await (await api.get(
      `/admissions/applications/${refusalId}`,
      { headers: { Authorization: `Bearer ${directionToken}` } },
    )).json()).version },
  })
  expect(refusedConversion.status()).toBe(409)

  const cancelName = `Annule${Date.now().toString().slice(-5)}`
  const cancelId = await createCandidate(page, cancelName)
  await selectCandidate(page, cancelName)
  await page.getByLabel('Motif d’annulation *').fill('Retrait du dossier dans le test E2E.')
  await page.getByRole('button', { name: 'Annuler la candidature' }).click()
  await expect(page.getByRole('status')).toContainText('Candidature annulée et motif enregistré')
  const cancelled = await api.get(`/admissions/applications/${cancelId}`, {
    headers: { Authorization: `Bearer ${directionToken}` },
  })
  const cancelledVersion = (await cancelled.json() as { version: number }).version
  const cancelledConversion = await api.post(`/admissions/applications/${cancelId}/convert`, {
    headers: { Authorization: `Bearer ${directionToken}` },
    data: { version: cancelledVersion },
  })
  expect(cancelledConversion.status()).toBe(409)

  const secretaryToken = await accessToken(page)
  const staleName = `Version${Date.now().toString().slice(-5)}`
  const staleDraftResponse = await api.post('/admissions/applications', {
    headers: { Authorization: `Bearer ${secretaryToken}` },
    data: {
      first_name: staleName, last_name: 'Kanku',
      candidate_data: { guardian_name: 'Parent E2E' },
      target_year_id: academicYearId, target_class_id: academicClassId,
    },
  })
  expect(staleDraftResponse.status()).toBe(201)
  const staleDraft = await staleDraftResponse.json() as { id: string; version: number }
  await page.goto('/app/admissions', { waitUntil: 'domcontentloaded' })
  await selectCandidate(page, staleName)
  const externallySubmitted = await api.post(
    `/admissions/applications/${staleDraft.id}/submit`, {
      headers: { Authorization: `Bearer ${secretaryToken}` },
      data: { version: staleDraft.version },
    },
  )
  expect(externallySubmitted.status()).toBe(200)
  const staleResponse = page.waitForResponse((response) =>
    response.url().endsWith(`/admissions/applications/${staleDraft.id}/submit`)
    && response.request().method() === 'POST',
  )
  await page.getByRole('button', { name: 'Transmettre le brouillon' }).click()
  expect((await staleResponse).status()).toBe(409)

  const teacherToken = await loginApi(TEACHER_EMAIL)
  const unauthorized = await api.get('/admissions/policy', {
    headers: { Authorization: `Bearer ${teacherToken}` },
  })
  expect(unauthorized.status()).toBe(403)
  const teacherPage = await browser.newPage()
  await loginPage(teacherPage, TEACHER_EMAIL)
  await teacherPage.goto('/app/admissions', { waitUntil: 'domcontentloaded' })
  await expect(teacherPage.getByRole('heading', { name: 'Accès non autorisé' })).toBeVisible()
  await expect(teacherPage.getByRole('heading', { name: 'Candidatures' })).toHaveCount(0)

  const otherAdminToken = await loginApi(OTHER_ADMIN_EMAIL, OTHER_TENANT_SLUG)
  const crossTenant = await api.get(`/admissions/applications/${refusalId}`, {
    headers: { Authorization: `Bearer ${otherAdminToken}` },
  })
  expect(crossTenant.status()).toBe(404)
  const otherAdminPage = await browser.newPage()
  await loginPage(otherAdminPage, OTHER_ADMIN_EMAIL, OTHER_TENANT_SLUG)
  await otherAdminPage.goto('/app/admissions', { waitUntil: 'domcontentloaded' })
  await expect(otherAdminPage.getByText(refusalName, { exact: true })).toHaveCount(0)

  const outagePage = await browser.newPage()
  await loginPage(outagePage, ADMIN_EMAIL)
  await outagePage.route('**/admissions/applications*', (route) => route.fulfill({
    status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'controlled outage' }),
  }))
  await outagePage.goto('/app/admissions', { waitUntil: 'domcontentloaded' })
  await expect(outagePage.getByRole('alert')).toBeVisible()

  await directionPage.close()
  await teacherPage.close()
  await otherAdminPage.close()
  await outagePage.close()
  expect(complementId).toBeTruthy()
})
