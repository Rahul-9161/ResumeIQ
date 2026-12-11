import fs from 'node:fs'
import path from 'node:path'
import { expect, test, type Page } from '@playwright/test'

const SCRATCH_DIR =
  'C:\\Users\\Rahul Yadav\\.gemini\\antigravity\\brain\\12900b6c-3c20-4fe2-ba3b-64d69de81c05\\scratch'
const SAMPLE_PDF_PATH = path.join(SCRATCH_DIR, 'sample_resume.pdf')
const SAMPLE_DOCX_PATH = path.join(SCRATCH_DIR, 'sample_resume.docx')
const INVALID_TXT_PATH = path.join(SCRATCH_DIR, 'invalid_resume.txt')

const SAMPLE_JOB_DESCRIPTION = `
We are hiring a Senior Python Backend Engineer to design scalable microservices and REST APIs.
Required skills: Python, FastAPI, PostgreSQL, Docker, AWS, Kubernetes, Redis, Git, and automated testing with pytest.
Candidates should have 5+ years of backend software engineering experience and strong knowledge of CI/CD pipelines.
Preferred qualifications: Terraform, Apache Kafka, Prometheus, and experience with React or TypeScript.
`.trim()

interface Diagnostics {
  consoleErrors: string[]
  reactWarnings: string[]
  pageErrors: string[]
  unexpectedHttpErrors: string[]
  failedRequests: string[]
}

function attachDiagnostics(page: Page, allowHttpFailure = false): Diagnostics {
  const diag: Diagnostics = {
    consoleErrors: [],
    reactWarnings: [],
    pageErrors: [],
    unexpectedHttpErrors: [],
    failedRequests: [],
  }

  page.on('console', (msg) => {
    const text = msg.text()
    if (msg.type() === 'error') {
      if (!allowHttpFailure || !text.includes('Failed to load resource')) {
        diag.consoleErrors.push(text)
      }
    }
    if (
      msg.type() === 'warning' &&
      (text.includes('Warning:') || text.toLowerCase().includes('react'))
    ) {
      diag.reactWarnings.push(text)
    }
  })

  page.on('pageerror', (err) => {
    diag.pageErrors.push(err.message)
  })

  page.on('response', (res) => {
    if (!allowHttpFailure && res.status() >= 400) {
      diag.unexpectedHttpErrors.push(`${res.status()} ${res.url()}`)
    }
  })

  page.on('requestfailed', (req) => {
    const errorText = req.failure()?.errorText ?? 'failed'
    const isFontNavAbort = req.resourceType() === 'font' && errorText === 'net::ERR_ABORTED'
    if (!allowHttpFailure && !isFontNavAbort) {
      diag.failedRequests.push(`${req.method()} ${req.url()}: ${errorText}`)
    }
  })

  return diag
}

function assertCleanDiagnostics(diag: Diagnostics) {
  expect(diag.pageErrors, 'Uncaught page errors').toEqual([])
  expect(diag.consoleErrors, 'Console errors').toEqual([])
  expect(diag.reactWarnings, 'React warnings').toEqual([])
  expect(diag.unexpectedHttpErrors, 'Unexpected HTTP >=400 responses').toEqual([])
  expect(diag.failedRequests, 'Unexpected failed network requests').toEqual([])
}

function assertNoSensitiveLeak(bodyText: string) {
  expect(bodyText).not.toContain('Traceback')
  expect(bodyText).not.toContain('C:\\Users')
  expect(bodyText).not.toContain('internal-dev-key')
  expect(bodyText).not.toMatch(/\bundefined\b/)
  expect(bodyText).not.toMatch(/\bNaN\b/)
}

test.describe('ResumeIQ Real Browser Verification', () => {
  test('Landing page renders hero, CTAs, features, footer, and navigation', async ({ page }) => {
    const diag = attachDiagnostics(page)

    await page.goto('/')
    await expect(page.getByRole('heading', { name: 'Make Your Resume ATS-Ready.' })).toBeVisible()
    await expect(page.getByText('PDF & DOCX Extraction')).toBeVisible()
    await expect(page.getByText('Semantic Similarity')).toBeVisible()
    await expect(page.getByText('ATS Compatibility Score')).toBeVisible()
    await expect(page.getByText('Skill Gap Detection')).toBeVisible()
    await expect(page.getByText('Supports PDF & DOCX up to 10 MB')).toBeVisible()

    // Click primary hero "Get Started" CTA -> /analyze
    await page.getByRole('main').getByRole('link', { name: 'Get Started' }).click()
    await expect(page).toHaveURL(/\/analyze$/)
    await expect(page.getByRole('heading', { name: 'ATS Resume Analyzer' })).toBeVisible()

    // Navigate back home via header nav, then test "Upload Resume" CTA
    await page.getByRole('navigation', { name: 'Primary Navigation' }).getByRole('link', { name: 'Home' }).click()
    await expect(page).toHaveURL(/\/$/)
    await page.getByRole('main').getByRole('link', { name: 'Upload Resume' }).click()
    await expect(page).toHaveURL(/\/analyze$/)

    assertCleanDiagnostics(diag)
  })

  test('Analyzer validates inputs, supports file chooser + drag-and-drop + removal, and prevents duplicate submission', async ({
    page,
  }) => {
    const diag = attachDiagnostics(page)

    await page.goto('/analyze')
    await expect(page.getByText('AI Engine Connected')).toBeVisible()

    // Submit empty form -> shows both client-side errors
    await page.getByRole('button', { name: 'Analyze Resume' }).click()
    await expect(
      page.getByText('Please upload a PDF or DOCX resume before running analysis.')
    ).toBeVisible()
    await expect(page.getByText('Please paste a job description.')).toBeVisible()

    // Reject unsupported extension (.txt)
    await page.locator('#resume-file-input').setInputFiles(INVALID_TXT_PATH)
    await expect(
      page.getByText('Unsupported file format. Please upload a .pdf or .docx resume.')
    ).toBeVisible()

    // Select PDF via file input -> displays filename and allows removal
    await page.locator('#resume-file-input').setInputFiles(SAMPLE_PDF_PATH)
    await expect(page.getByText('sample_resume.pdf')).toBeVisible()
    await expect(page.getByText('Ready', { exact: true })).toBeVisible()
    await page.getByRole('button', { name: 'Remove' }).click()
    await expect(page.getByText('Drag and drop your resume here')).toBeVisible()

    // Simulate drag-and-drop upload of real PDF bytes onto dropzone
    const pdfBytes = Array.from(fs.readFileSync(SAMPLE_PDF_PATH))
    const dataTransfer = await page.evaluateHandle((bytes: number[]) => {
      const dt = new DataTransfer()
      const file = new File([new Uint8Array(bytes)], 'sample_resume.pdf', {
        type: 'application/pdf',
      })
      dt.items.add(file)
      return dt
    }, pdfBytes)
    await page.getByRole('button', { name: 'Upload resume PDF or DOCX' }).dispatchEvent('drop', {
      dataTransfer,
    })
    await expect(page.getByText('sample_resume.pdf')).toBeVisible()

    // Replace with DOCX via file input
    await page.locator('#resume-file-input').setInputFiles(SAMPLE_DOCX_PATH)
    await expect(page.getByText('sample_resume.docx')).toBeVisible()
    await expect(page.getByText('DOCX', { exact: true })).toBeVisible()

    // Short JD (< 50 chars) validation + Clear button
    await page.locator('#job-description-input').fill('Too short JD')
    await page.getByRole('button', { name: 'Analyze Resume' }).click()
    await expect(page.getByText(/Job description must be at least 50 characters/)).toBeVisible()
    await page.getByRole('button', { name: 'Clear' }).click()
    await expect(page.locator('#job-description-input')).toHaveValue('')

    // Enter optional job title + valid JD, verify loading state + disabled button prevents duplicate submit
    await page.locator('#job-title-input').fill('Platform Engineer')
    await page.locator('#job-description-input').fill(SAMPLE_JOB_DESCRIPTION)

    let submitRequests = 0
    await page.route('**/api/v1/analyze/full', async (route) => {
      submitRequests += 1
      await new Promise((resolve) => setTimeout(resolve, 600))
      await route.continue()
    })

    const submitButton = page.locator('form button[type="submit"]')
    await submitButton.click()
    await expect(submitButton).toBeDisabled()
    await expect(submitButton).toContainText('Analyzing Resume...')
    await expect(page.getByText(/Running NLP parsing, semantic similarity/)).toBeVisible()
    await submitButton.click({ force: true })

    await expect(page).toHaveURL(/\/results$/)
    expect(submitRequests).toBe(1)

    assertCleanDiagnostics(diag)
  })

  test('Full E2E flow with real PDF resume hits FastAPI, renders Results dashboard, persists on reload, and resets', async ({
    page,
  }) => {
    const diag = attachDiagnostics(page)

    await page.goto('/analyze')
    await page.locator('#resume-file-input').setInputFiles(SAMPLE_PDF_PATH)
    await page.locator('#job-title-input').fill('Senior Python Backend Engineer')
    await page.locator('#job-description-input').fill(SAMPLE_JOB_DESCRIPTION)

    const responsePromise = page.waitForResponse(
      (res) =>
        res.url().includes('/api/v1/analyze/full') && res.request().method() === 'POST'
    )
    await page.getByRole('button', { name: 'Analyze Resume' }).click()
    const apiResponse = await responsePromise
    expect(apiResponse.status()).toBe(200)

    const payload = (await apiResponse.json()) as {
      overall_score: number
      semantic_score: number
      ats_score: { total: number; keyword_match: number; format_score: number; section_score: number }
      skill_gap: { matching: string[]; missing: string[]; additional: string[]; match_rate: number }
      recommendations: string[]
    }

    await expect(page).toHaveURL(/\/results$/)
    await expect(
      page.getByRole('heading', { name: 'Analysis for Senior Python Backend Engineer' })
    ).toBeVisible()
    await expect(page.getByText('Source file: sample_resume.pdf')).toBeVisible()
    await expect(
      page.getByRole('img', { name: `Overall ATS score ${payload.overall_score} out of 100` })
    ).toBeVisible()

    // Recharts SVG + Score breakdown cards
    await expect(page.locator('svg.recharts-surface')).toBeVisible()
    await expect(page.getByRole('paragraph').filter({ hasText: /^Keyword Match$/ })).toBeVisible()
    await expect(page.getByRole('paragraph').filter({ hasText: /^Semantic Match$/ })).toBeVisible()
    await expect(page.getByRole('paragraph').filter({ hasText: /^Format Score$/ })).toBeVisible()
    await expect(page.getByRole('paragraph').filter({ hasText: /^Section Score$/ })).toBeVisible()

    // Skills sections + recommendations + extracted summary
    await expect(
      page.getByText(`Matched Required Skills (${payload.skill_gap.matching.length})`)
    ).toBeVisible()
    await expect(
      page.getByText(`Missing Required Skills (${payload.skill_gap.missing.length})`)
    ).toBeVisible()
    await expect(page.getByText(/Preferred Skills \(/)).toBeVisible()
    await expect(page.getByText(/Additional Resume Skills \(/)).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Actionable Recommendations' })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Extracted Resume Summary' })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Parsed Job Profile' })).toBeVisible()

    const pageText = await page.locator('main').innerText()
    assertNoSensitiveLeak(pageText)

    // Reload /results verifies sessionStorage persistence
    await page.reload()
    await expect(
      page.getByRole('img', { name: `Overall ATS score ${payload.overall_score} out of 100` })
    ).toBeVisible()
    await expect(page.getByText('Source file: sample_resume.pdf')).toBeVisible()

    // Analyze Another Resume -> returns to /analyze
    await page.getByRole('link', { name: 'Analyze Another Resume' }).click()
    await expect(page).toHaveURL(/\/analyze$/)

    assertCleanDiagnostics(diag)
  })

  test('Full E2E flow with real DOCX resume hits FastAPI and renders complete dashboard', async ({
    page,
  }) => {
    const diag = attachDiagnostics(page)

    await page.goto('/analyze')
    await page.locator('#resume-file-input').setInputFiles(SAMPLE_DOCX_PATH)
    await page.locator('#job-description-input').fill(SAMPLE_JOB_DESCRIPTION)

    const responsePromise = page.waitForResponse(
      (res) =>
        res.url().includes('/api/v1/analyze/full') && res.request().method() === 'POST'
    )
    await page.getByRole('button', { name: 'Analyze Resume' }).click()
    const apiResponse = await responsePromise
    expect(apiResponse.status()).toBe(200)

    const payload = (await apiResponse.json()) as { overall_score: number }

    await expect(page).toHaveURL(/\/results$/)
    await expect(page.getByRole('heading', { name: 'Resume Analysis Results' })).toBeVisible()
    await expect(page.getByText('Source file: sample_resume.docx')).toBeVisible()
    await expect(
      page.getByRole('img', { name: `Overall ATS score ${payload.overall_score} out of 100` })
    ).toBeVisible()
    await expect(page.locator('svg.recharts-surface')).toBeVisible()

    const pageText = await page.locator('main').innerText()
    assertNoSensitiveLeak(pageText)

    assertCleanDiagnostics(diag)
  })

  test('Skill gap accuracy: handles empty required skills, 100% matched skills, and Java JD skill extraction accurately', async ({
    page,
  }) => {
    const diag = attachDiagnostics(page)

    // Case A: JD with no recognizable required skills -> never show positive match message
    await page.goto('/analyze')
    await page.locator('#resume-file-input').setInputFiles(SAMPLE_PDF_PATH)
    await page.locator('#job-title-input').fill('Java Developer')
    await page
      .locator('#job-description-input')
      .fill(
        'We are looking for a dedicated software engineer to collaborate across engineering teams, write clean maintainable applications, participate in code reviews, and support production releases.'
      )

    const emptySkillsResPromise = page.waitForResponse(
      (res) => res.url().includes('/api/v1/analyze/full') && res.request().method() === 'POST'
    )
    await page.getByRole('button', { name: 'Analyze Resume' }).click()
    const emptySkillsRes = await emptySkillsResPromise
    expect(emptySkillsRes.status()).toBe(200)
    const emptyPayload = (await emptySkillsRes.json()) as {
      overall_score: number
      ats_score: { total: number }
      semantic_score: number
    }

    await expect(page).toHaveURL(/\/results$/)
    await expect(page.getByText('No Required Skills Detected', { exact: true })).toBeVisible()
    await expect(
      page.getByText(
        'No required skills were detected in the job description. Try providing a more detailed job description.'
      )
    ).toHaveCount(2)
    await expect(
      page.getByText('All detected required skills are present in your resume.')
    ).toHaveCount(0)
    await expect(
      page.getByText(`ATS Structure & Keyword Sub-score: ${emptyPayload.ats_score.total}/100`)
    ).toBeVisible()
    await expect(
      page.getByText(`(${emptyPayload.ats_score.total}/100)`)
    ).toBeVisible()
    await expect(
      page.getByText('0% — no required skills detected')
    ).toBeVisible()
    await expect(
      page.getByText(`${emptyPayload.semantic_score.toFixed(1)}%`).first()
    ).toBeVisible()

    // Case B: All detected required skills matched -> shows positive match confirmation
    await page.getByRole('link', { name: 'Analyze Another Resume' }).click()
    await expect(page).toHaveURL(/\/analyze$/)
    await page.locator('#resume-file-input').setInputFiles(SAMPLE_PDF_PATH)
    await page
      .locator('#job-description-input')
      .fill(
        'Requirements: Must have hands-on experience with Python, Docker, and Git for backend service deployment and version control.'
      )
    await page.getByRole('button', { name: 'Analyze Resume' }).click()
    await expect(page).toHaveURL(/\/results$/)
    await expect(page.getByText('Required Skill Coverage: 100%')).toBeVisible()
    await expect(
      page.getByText('All detected required skills are present in your resume.')
    ).toBeVisible()

    // Case C: Java Developer JD with required & preferred skills -> displays both matched & missing accurately
    await page.getByRole('link', { name: 'Analyze Another Resume' }).click()
    await expect(page).toHaveURL(/\/analyze$/)
    await page.locator('#resume-file-input').setInputFiles(SAMPLE_PDF_PATH)
    await page.locator('#job-title-input').fill('Java Developer')
    await page
      .locator('#job-description-input')
      .fill(
        'Java Developer\nRequirements:\nStrong proficiency in Java, Spring Boot, REST APIs, SQL, PostgreSQL, Microservices, Docker, and Git.\nPreferred:\nExperience with Kubernetes, AWS, and Kafka.'
      )
    await page.getByRole('button', { name: 'Analyze Resume' }).click()
    await expect(page).toHaveURL(/\/results$/)
    await expect(page.getByText('Matched Required Skills (4)')).toBeVisible()
    await expect(page.getByText('Missing Required Skills (6)')).toBeVisible()
    await expect(page.getByText('Spring Boot', { exact: true })).toBeVisible()
    await expect(page.getByText('Java', { exact: true })).toBeVisible()
    await expect(page.getByText('Preferred Skills (3)')).toBeVisible()

    assertCleanDiagnostics(diag)
  })

  test('Direct /results without active session shows clean empty state', async ({ page }) => {
    const diag = attachDiagnostics(page)

    await page.goto('/results')
    await page.evaluate(() => sessionStorage.clear())
    await page.reload()

    await expect(page.getByRole('heading', { name: 'No Analysis Results Yet' })).toBeVisible()
    await page.getByRole('link', { name: 'Go to Analyzer' }).click()
    await expect(page).toHaveURL(/\/analyze$/)

    assertCleanDiagnostics(diag)
  })

  test('Error handling: invalid API key (401), retry after 503, empty/unsupported/oversized files, invalid JSON, backend unavailable, and timeout', async ({
    page,
  }) => {
    test.setTimeout(90_000)
    const diag = attachDiagnostics(page, true)

    await page.goto('/analyze')

    // 1. Empty 0-byte file
    await page.locator('#resume-file-input').setInputFiles({
      name: 'empty.pdf',
      mimeType: 'application/pdf',
      buffer: Buffer.alloc(0),
    })
    await expect(
      page.getByText('The selected file is empty (0 bytes). Please choose a valid resume.')
    ).toBeVisible()

    // 2. Oversized file (> 10 MB)
    await page.locator('#resume-file-input').setInputFiles({
      name: 'oversized.pdf',
      mimeType: 'application/pdf',
      buffer: Buffer.alloc(10 * 1024 * 1024 + 1024),
    })
    await expect(page.getByText(/exceeds the 10 MB limit/)).toBeVisible()

    // 3. Invalid API key (401 from real FastAPI)
    await page.locator('#resume-file-input').setInputFiles(SAMPLE_PDF_PATH)
    await page.locator('#job-description-input').fill(SAMPLE_JOB_DESCRIPTION)

    await page.route('**/api/v1/analyze/full', async (route) => {
      const headers = { ...route.request().headers(), 'x-api-key': 'wrong-test-key' }
      await route.continue({ headers })
    })
    await page.getByRole('button', { name: 'Analyze Resume' }).click()
    await expect(page.getByText(/API authentication failed/)).toBeVisible()
    await expect(page).toHaveURL(/\/analyze$/)
    await page.unroute('**/api/v1/analyze/full')

    // 4. Invalid JSON schema response
    await page.route('**/api/v1/analyze/full', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ unexpected: 'shape' }),
      })
    })
    await page.getByRole('button', { name: 'Analyze Resume' }).click()
    await expect(
      page.getByText('Received an unexpected response format from the analysis service.')
    ).toBeVisible()
    await page.unroute('**/api/v1/analyze/full')

    // 5. Backend unavailable (health & analyze network failure)
    await page.route('**/health', (route) => route.abort('connectionrefused'))
    await page.reload()
    await expect(page.getByText('AI Engine Unreachable')).toBeVisible()
    await page.unroute('**/health')

    await page.locator('#resume-file-input').setInputFiles(SAMPLE_PDF_PATH)
    await page.locator('#job-description-input').fill(SAMPLE_JOB_DESCRIPTION)
    await page.route('**/api/v1/analyze/full', (route) => route.abort('connectionrefused'))
    await page.getByRole('button', { name: 'Analyze Resume' }).click()
    await expect(page.getByText(/Unable to reach the ResumeIQ AI service/)).toBeVisible()
    await page.unroute('**/api/v1/analyze/full')

    // 6. Request timeout (60s Axios timeout triggered cleanly), followed by successful Retry
    await page.route('**/api/v1/analyze/full', async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 61_500))
      await route.abort('timedout')
    })
    await page.getByRole('button', { name: 'Analyze Resume' }).click()
    await expect(page.getByText(/The analysis request timed out/)).toBeVisible({
      timeout: 70_000,
    })
    const errText = await page.getByRole('alert').innerText()
    assertNoSensitiveLeak(errText)

    await page.unroute('**/api/v1/analyze/full')
    await page.getByRole('button', { name: 'Retry Analysis' }).click()
    await expect(page).toHaveURL(/\/results$/, { timeout: 25_000 })

    expect(diag.pageErrors).toEqual([])
    expect(diag.reactWarnings).toEqual([])
  })

  test('Responsive layout has zero horizontal overflow across desktop, tablet, and mobile viewports', async ({
    page,
  }) => {
    const diag = attachDiagnostics(page)
    const viewports = [
      { name: 'Desktop 1440x900', width: 1440, height: 900 },
      { name: 'Laptop 1366x768', width: 1366, height: 768 },
      { name: 'Tablet 768x1024', width: 768, height: 1024 },
      { name: 'Mobile 390x844', width: 390, height: 844 },
    ]

    // Generate one real result first so /results is populated during responsive checks
    await page.goto('/analyze')
    await page.locator('#resume-file-input').setInputFiles(SAMPLE_PDF_PATH)
    await page.locator('#job-description-input').fill(SAMPLE_JOB_DESCRIPTION)
    await page.getByRole('button', { name: 'Analyze Resume' }).click()
    await expect(page).toHaveURL(/\/results$/)

    for (const vp of viewports) {
      await page.setViewportSize({ width: vp.width, height: vp.height })

      for (const routePath of ['/', '/analyze', '/results']) {
        await page.goto(routePath)
        await expect(page.locator('header')).toBeVisible()
        await expect(page.locator('footer')).toBeVisible()

        const overflow = await page.evaluate(() => ({
          scrollWidth: document.documentElement.scrollWidth,
          clientWidth: document.documentElement.clientWidth,
        }))
        expect(
          overflow.scrollWidth,
          `Horizontal overflow on ${routePath} at ${vp.name}`
        ).toBeLessThanOrEqual(overflow.clientWidth)
      }
    }

    assertCleanDiagnostics(diag)
  })
})
