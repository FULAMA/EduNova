import { expect, test } from '@playwright/test'

const FRONTEND_URL =
  process.env.EDUNOVA_E2E_FRONTEND_URL ?? 'http://127.0.0.1:5178'
const ALLOW_MUTATIONS = process.env.EDUNOVA_E2E_ALLOW_MUTATIONS === 'true'

test('admin creates a student and collects a fee in installments', async ({ page }) => {
  test.setTimeout(90_000)
  test.skip(!ALLOW_MUTATIONS, 'Requires a disposable database for account and payment mutations.')

  const suffix = `${Date.now()}`
  const email = `workflow.${suffix}@example.test`
  const password = 'Workflow-E2E-Password-2026!'
  const chargeDescription = `Frais E2E ${suffix}`

  await page.goto(`${FRONTEND_URL}/register`, { waitUntil: 'domcontentloaded' })
  await page.getByLabel(/Nom de l.établissement/).fill(`École E2E ${suffix}`)
  await page.getByLabel(/Nom complet du responsable/).fill('Aline Test')
  await page.getByLabel(/Adresse e-mail/).fill(email)
  await page.locator('input[name="password"]').fill(password)
  await page.locator('input[name="confirm_password"]').fill(password)

  const registration = page.waitForResponse((response) =>
    response.url().endsWith('/auth/register-establishment') &&
    response.request().method() === 'POST',
  )
  await page.getByRole('button', { name: /Créer mon établissement/ }).click()
  expect((await registration).status()).toBe(201)

  await page.goto(`${FRONTEND_URL}/login`, { waitUntil: 'domcontentloaded' })
  await page.getByLabel('Adresse e-mail').fill(email)
  await page.locator('input[autocomplete="current-password"]').fill(password)
  const login = page.waitForResponse((response) =>
    response.url().endsWith('/auth/login') && response.request().method() === 'POST',
  )
  await page.getByRole('button', { name: 'Se connecter', exact: true }).click()
  expect((await login).status()).toBe(200)

  await page.goto(`${FRONTEND_URL}/app/students`, { waitUntil: 'domcontentloaded' })
  await expect(page.getByRole('heading', { name: 'Élèves', exact: true }))
    .toBeVisible()
  await page.locator('details.students-page__create-panel > summary').click()
  await page.getByLabel('Prénom', { exact: true }).fill('Aline')
  await page.getByLabel('Nom', { exact: true }).fill('Kanku')
  await page.getByLabel('Matricule scolaire (facultatif)').fill(`EL-${suffix}`)
  await page.getByLabel('Postnom', { exact: true }).fill('Mbuyi')
  await page.getByLabel('Adresse de résidence').fill('12, avenue de la Paix')

  const personalGroups = page.locator('details.student-personal-fields')
  await personalGroups.nth(1).locator('summary').click()
  await page.getByLabel('Nom du père').fill('Joseph Kanku')
  await page.getByLabel('Profession du père').fill('Enseignant')
  await page.getByLabel('Nom de la mère').fill('Marie Mbuyi')
  await page.getByLabel('Profession de la mère').fill('Infirmière')
  await page.getByLabel('Nom du tuteur déclaré').fill('Paul Mbuyi')
  await personalGroups.nth(2).locator('summary').click()
  await page.getByLabel('Antécédents médicaux familiaux utiles au suivi')
    .fill('Information facultative pour le suivi de l’élève.')

  await page.getByRole('button', { name: 'Créer l’élève', exact: true }).click()
  await expect(page.getByRole('status')).toContainText('Aline Kanku a été ajouté.')
  await page.getByRole('link', { name: /Aline Kanku/ }).click()
  await expect(page.getByRole('heading', { name: 'Aline Kanku' })).toBeVisible()
  await expect(page.getByText('EL-' + suffix, { exact: true })).toBeVisible()
  await expect(page.getByText('Joseph Kanku', { exact: true })).toBeVisible()
  await expect(page.getByText('Marie Mbuyi', { exact: true })).toBeVisible()
  await expect(page.getByText('Enseignant', { exact: true })).toBeVisible()
  await expect(page.getByText('Infirmière', { exact: true })).toBeVisible()
  await expect(page.getByText('Paul Mbuyi', { exact: true })).toBeVisible()
  await expect(page.getByText('Information facultative pour le suivi de l’élève.', { exact: true }))
    .toBeVisible()

  await page.goto(`${FRONTEND_URL}/app/finance`, { waitUntil: 'domcontentloaded' })
  await expect(page.getByRole('heading', { name: 'Frais, paiements et reçus' }))
    .toBeVisible()
  await page.locator('section[aria-labelledby="finance-student-title"] select')
    .selectOption({ label: 'Aline Kanku' })
  await page.locator('section[aria-labelledby="finance-charges-title"] details.finance-secondary-action > summary')
    .click()
  const addCharge = page.getByRole('form', { name: 'Ajouter des frais' })
  await addCharge.getByLabel('Description').fill(chargeDescription)
  await addCharge.getByLabel('Montant').fill('100')
  await addCharge.getByRole('button', { name: 'Ajouter les frais' }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Frais enregistré' }))
    .toBeVisible()

  const paymentForm = page.getByRole('form', { name: 'Enregistrer un paiement' })
  await paymentForm.getByLabel('Frais à payer').selectOption({ index: 1 })
  await paymentForm.getByLabel('Montant (USD)').fill('40')
  await paymentForm.getByRole('button', { name: 'Vérifier le versement' }).click()
  await page.getByRole('alertdialog', { name: 'Confirmer le paiement en espèces' })
    .getByRole('button', { name: 'Confirmer la réception' }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Encaissement confirmé' }))
    .toBeVisible()
  let chargeRow = page.getByRole('row').filter({ hasText: chargeDescription })
  await expect(chargeRow).toContainText('Partiellement payé')
  await expect(chargeRow).toContainText('60')

  await paymentForm.getByLabel('Frais à payer').selectOption({ index: 1 })
  await paymentForm.getByRole('button', { name: 'Vérifier le versement' }).click()
  await page.getByRole('alertdialog', { name: 'Confirmer le paiement en espèces' })
    .getByRole('button', { name: 'Confirmer la réception' }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Encaissement confirmé' }))
    .toBeVisible()
  chargeRow = page.getByRole('row').filter({ hasText: chargeDescription })
  await expect(chargeRow).toContainText('En ordre')
  await expect(chargeRow).toContainText('0')
})
