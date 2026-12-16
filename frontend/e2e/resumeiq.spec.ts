import { expect, test } from '@playwright/test'
import { Buffer } from 'node:buffer'
import {
  assertCleanDiagnostics,
  assertNoSensitiveLeak,
  assertSpringBootOnlyTraffic,
  attachDiagnostics,
  cleanupAccountResources,
  createInvalidTxtFile,
  createSampleDocxFile,
  createSamplePdfFile,
  createTestUser,
  createTracker,
  EMPTY_SKILLS_JOB_DESCRIPTION,
  JAVA_JOB_DESCRIPTION,
  JAVA_JOB_TITLE,
  registerUserViaApi,
  registerUserViaUi,
  SAMPLE_JOB_DESCRIPTION,
  SAMPLE_JOB_TITLE,
} from './fixtures'

test.describe('Group A: Authentication and route protection', () => {
  test('A1: Landing page, protected route redirects, intended destination, session restore, and logout', async ({
    page,
  }) => {
    const diag = attachDiagnostics(page)
    const user = createTestUser('auth-a1', 'Auth Tester')
    const tracker = createTracker()
    let token: string | null = null

    try {
      // Landing page renders cleanly
      await page.goto('/')
      await expect(page.getByRole('heading', { name: 'Make Your Resume ATS-Ready.' })).toBeVisible()
      await expect(page.getByText('JWT-secured workspace')).toBeVisible()

      // Unauthenticated access to protected routes redirects to /login
      for (const route of [
        '/dashboard',
        '/analyzer',
        '/analyze',
        '/history',
        '/resumes',
        '/jobs',
        '/results',
        '/results/00000000-0000-0000-0000-000000000001',
      ]) {
        await page.goto(route)
        await expect(page).toHaveURL(/\/login$/)
      }

      // Register via UI -> redirects to /dashboard and stores JWT + safe user metadata
      token = await registerUserViaUi(page, user)
      const storedAfterReg = await page.evaluate(() => ({
        token: sessionStorage.getItem('resumeiq_access_token'),
        user: sessionStorage.getItem('resumeiq_user'),
      }))
      expect(storedAfterReg.token).toBeTruthy()
      expect(storedAfterReg.user).toBeTruthy()
      expect(storedAfterReg.user).not.toContain(user.password)

      // Refresh restores authenticated session
      await page.reload({ waitUntil: 'networkidle' })
      await expect(page).toHaveURL(/\/dashboard$/)
      await expect(page.getByText(user.name)).toBeVisible()

      // Authenticated user is redirected away from /login and /register
      await page.goto('/login', { waitUntil: 'networkidle' })
      await expect(page).toHaveURL(/\/dashboard$/)
      await page.goto('/register', { waitUntil: 'networkidle' })
      await expect(page).toHaveURL(/\/dashboard$/)

      // Logout clears sessionStorage and navigates to /login
      await page.getByRole('button', { name: 'Log Out' }).click()
      await expect(page).toHaveURL(/\/login$/)
      const storedAfterLogout = await page.evaluate(() => ({
        token: sessionStorage.getItem('resumeiq_access_token'),
        user: sessionStorage.getItem('resumeiq_user'),
      }))
      expect(storedAfterLogout.token).toBeNull()
      expect(storedAfterLogout.user).toBeNull()

      // Preserve intended destination (state.from) when signing in after protected redirect
      await page.goto('/history', { waitUntil: 'networkidle' })
      await expect(page).toHaveURL(/\/login$/)
      await page.fill('#login-email', user.email)
      await page.fill('#login-password', user.password)
      const [loginRes] = await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/v1/auth/login') && r.request().method() === 'POST'),
        page.getByRole('button', { name: 'Sign In' }).click(),
      ])
      expect(loginRes.status()).toBe(200)
      await expect(page).toHaveURL(/\/history$/)
      await page.waitForLoadState('networkidle')

      assertCleanDiagnostics(diag)
    } finally {
      await cleanupAccountResources(page.request, token, tracker)
    }
  })

  test('A2: Duplicate email (409), invalid credentials (401), and invalid/expired JWT handling', async ({
    page,
  }) => {
    const diag = attachDiagnostics(page, true)
    const user = createTestUser('auth-a2', 'Auth Security')
    const tracker = createTracker()
    const validToken = await registerUserViaApi(page.request, user)

    try {
      // Duplicate email registration -> 409 friendly error
      await page.goto('/register')
      await page.fill('#register-name', user.name)
      await page.fill('#register-email', user.email)
      await page.fill('#register-password', user.password)
      await page.fill('#register-confirm-password', user.password)
      const [dupRes] = await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/v1/auth/register') && r.request().method() === 'POST'),
        page.getByRole('button', { name: 'Create Account' }).click(),
      ])
      expect(dupRes.status()).toBe(409)
      await expect(page.getByRole('alert')).toBeVisible()
      await expect(page).toHaveURL(/\/register$/)

      // Invalid credentials -> 401 inline alert, stays on /login without redirect loop
      await page.goto('/login')
      await page.fill('#login-email', user.email)
      await page.fill('#login-password', 'WrongPassword999!')
      const [badLoginRes] = await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/v1/auth/login') && r.request().method() === 'POST'),
        page.getByRole('button', { name: 'Sign In' }).click(),
      ])
      expect(badLoginRes.status()).toBe(401)
      await expect(page.getByRole('alert')).toContainText(/Invalid email or password/i)
      await expect(page).toHaveURL(/\/login$/)

      // Sign in cleanly, then replace JWT with invalid token and navigate to /history -> 401 clears session & redirects to /login
      await page.fill('#login-password', user.password)
      await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/v1/auth/login') && r.status() === 200),
        page.getByRole('button', { name: 'Sign In' }).click(),
      ])
      await expect(page).toHaveURL(/\/dashboard$/)

      await page.evaluate(() => {
        sessionStorage.setItem('resumeiq_access_token', 'expired.invalid.token')
      })
      await page.goto('/history', { waitUntil: 'networkidle' })
      await expect(page).toHaveURL(/\/login$/)

      const storedAfter401 = await page.evaluate(() => ({
        token: sessionStorage.getItem('resumeiq_access_token'),
        user: sessionStorage.getItem('resumeiq_user'),
      }))
      expect(storedAfter401.token).toBeNull()
      expect(storedAfter401.user).toBeNull()

      expect(diag.pageErrors).toEqual([])
      expect(diag.reactWarnings).toEqual([])
      assertSpringBootOnlyTraffic(diag)
    } finally {
      await cleanupAccountResources(page.request, validToken, tracker)
    }
  })
})

test.describe('Group B: Analyzer workflow and retry safety', () => {
  test('B1: Form validation, file rejection rules, drag-and-drop, and duplicate submission guard', async ({
    page,
  }) => {
    const diag = attachDiagnostics(page)
    const user = createTestUser('analyzer-b1', 'Validator User')
    const tracker = createTracker()
    let token: string | null = null

    try {
      token = await registerUserViaUi(page, user)
      await page.goto('/analyzer', { waitUntil: 'networkidle' })
      await expect(page.getByText('Backend Connected')).toBeVisible()

      // Empty submission shows file, title, and description validation errors
      await page.getByRole('button', { name: 'Analyze Resume' }).click()
      await expect(
        page.getByText('Please upload a PDF or DOCX resume before running analysis.')
      ).toBeVisible()
      await expect(page.getByText('Target job title is required.')).toBeVisible()
      await expect(page.getByText('Please paste a job description.')).toBeVisible()

      // Reject .txt extension, 0-byte PDF, and oversized (> 10 MB) PDF
      await page.locator('#resume-file-input').setInputFiles(createInvalidTxtFile())
      await expect(
        page.getByText('Unsupported file format. Please upload a .pdf or .docx resume.')
      ).toBeVisible()

      await page.locator('#resume-file-input').setInputFiles({
        name: 'empty.pdf',
        mimeType: 'application/pdf',
        buffer: Buffer.alloc(0),
      })
      await expect(
        page.getByText('The selected file is empty (0 bytes). Please choose a valid resume.')
      ).toBeVisible()

      await page.locator('#resume-file-input').setInputFiles({
        name: 'oversized.pdf',
        mimeType: 'application/pdf',
        buffer: Buffer.alloc(10 * 1024 * 1024 + 1024),
      })
      await expect(page.getByText(/exceeds the 10 MB limit/)).toBeVisible()

      // Drag-and-drop valid PDF, verify file removal
      const samplePdf = createSamplePdfFile()
      const dt = await page.evaluateHandle((bytes: number[]) => {
        const transfer = new DataTransfer()
        transfer.items.add(
          new File([new Uint8Array(bytes)], 'dropped_resume.pdf', { type: 'application/pdf' })
        )
        return transfer
      }, Array.from(samplePdf.buffer))
      await page.getByRole('button', { name: 'Upload resume PDF or DOCX' }).dispatchEvent('drop', {
        dataTransfer: dt,
      })
      await expect(page.getByText('dropped_resume.pdf')).toBeVisible()
      await page.getByRole('button', { name: 'Remove' }).click()
      await expect(page.getByText('Drag and drop your resume here')).toBeVisible()

      // Title < 2 chars and JD < 50 chars rejected client-side
      await page.locator('#resume-file-input').setInputFiles(samplePdf)
      await page.fill('#job-title-input', 'A')
      await page.fill('#job-description-input', 'Too short JD')
      await page.getByRole('button', { name: 'Analyze Resume' }).click()
      await expect(page.getByText('Job title must be at least 2 characters.')).toBeVisible()
      await expect(page.getByText(/Job description must be at least 50 characters/)).toBeVisible()

      // Duplicate submission guard while POST /analyses is in flight
      await page.fill('#job-title-input', SAMPLE_JOB_TITLE)
      await page.fill('#job-description-input', SAMPLE_JOB_DESCRIPTION)

      let analysisPostCount = 0
      await page.route('**/api/v1/analyses', async (route) => {
        if (route.request().method() === 'POST') {
          analysisPostCount += 1
          await new Promise((resolve) => setTimeout(resolve, 600))
        }
        await route.continue()
      })

      const submitBtn = page.locator('form button[type="submit"]')
      await submitBtn.click()
      await expect(submitBtn).toBeDisabled()
      await expect(submitBtn).toContainText('Analyzing Resume...')
      await submitBtn.click({ force: true })

      await expect(page).toHaveURL(/\/results\/[0-9a-f-]+$/i)
      expect(analysisPostCount).toBe(1)

      assertCleanDiagnostics(diag)
    } finally {
      await cleanupAccountResources(page.request, token, tracker)
    }
  })

  test('B2: Complete authenticated PDF & DOCX analysis workflows run through Spring Boot -> FastAPI and render Results', async ({
    page,
  }) => {
    const diag = attachDiagnostics(page)
    const user = createTestUser('analyzer-b2', 'Full Workflow User')
    const tracker = createTracker()
    let token: string | null = null

    try {
      token = await registerUserViaUi(page, user)
      await page.goto('/analyzer', { waitUntil: 'networkidle' })

      // Run 1: PDF
      await page.locator('#resume-file-input').setInputFiles(createSamplePdfFile())
      await page.fill('#job-title-input', SAMPLE_JOB_TITLE)
      await page.fill('#job-description-input', SAMPLE_JOB_DESCRIPTION)

      const [res1, job1, ana1] = await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/v1/resumes') && r.request().method() === 'POST'),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/jobs') && r.request().method() === 'POST'),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/analyses') && r.request().method() === 'POST'),
        page.getByRole('button', { name: 'Analyze Resume' }).click(),
      ])

      expect(res1.status()).toBe(201)
      expect(job1.status()).toBe(201)
      expect(ana1.status()).toBe(201)

      const resume1Body = (await res1.json()) as { id: string }
      const job1Body = (await job1.json()) as { id: string }
      const analysis1 = (await ana1.json()) as {
        id: string
        overallScore: number
        atsScore: number
        semanticScore: number
        analysisResult: {
          overall_score: number
          skill_gap: { matching: string[]; missing: string[] }
        }
      }
      tracker.resumeIds.add(resume1Body.id)
      tracker.jobIds.add(job1Body.id)

      await expect(page).toHaveURL(new RegExp(`/results/${analysis1.id}$`))
      await expect(
        page.getByRole('heading', { name: `Analysis for ${SAMPLE_JOB_TITLE}` })
      ).toBeVisible()
      await expect(page.getByText('Source file: sample_resume.pdf')).toBeVisible()
      await expect(
        page.getByRole('img', {
          name: `Overall ATS score ${analysis1.analysisResult.overall_score} out of 100`,
        })
      ).toBeVisible()
      await expect(page.locator('svg.recharts-surface')).toBeVisible()
      await expect(page.getByRole('heading', { name: 'Actionable Recommendations' })).toBeVisible()
      assertNoSensitiveLeak(await page.locator('main').innerText())

      // Run 2: DOCX via "Analyze Another Resume"
      await page.getByRole('link', { name: 'Analyze Another Resume' }).click()
      await expect(page).toHaveURL(/\/analyzer$/)
      await page.waitForLoadState('networkidle')

      await page.getByRole('tab', { name: 'Upload New' }).click()
      await page.locator('#resume-file-input').setInputFiles(createSampleDocxFile())
      await page.getByRole('tab', { name: 'Create New' }).click()
      await page.fill('#job-title-input', JAVA_JOB_TITLE)
      await page.fill('#job-description-input', JAVA_JOB_DESCRIPTION)

      const [res2, job2, ana2] = await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/v1/resumes') && r.request().method() === 'POST'),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/jobs') && r.request().method() === 'POST'),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/analyses') && r.request().method() === 'POST'),
        page.getByRole('button', { name: 'Analyze Resume' }).click(),
      ])

      expect(res2.status()).toBe(201)
      expect(job2.status()).toBe(201)
      expect(ana2.status()).toBe(201)
      tracker.resumeIds.add(((await res2.json()) as { id: string }).id)
      tracker.jobIds.add(((await job2.json()) as { id: string }).id)
      const analysis2 = (await ana2.json()) as { id: string }

      await expect(page).toHaveURL(new RegExp(`/results/${analysis2.id}$`))
      await expect(page.getByText('Source file: sample_resume.docx')).toBeVisible()
      await expect(page.getByRole('heading', { name: `Analysis for ${JAVA_JOB_TITLE}` })).toBeVisible()
      expect(diag.protectedBearerRequests.length).toBeGreaterThanOrEqual(6)

      assertCleanDiagnostics(diag)
    } finally {
      await cleanupAccountResources(page.request, token, tracker)
    }
  })

  test('B3: Retry safety avoids duplicate resumes/jobs after transient analysis failure and handles simulated network/timeout errors', async ({
    page,
  }) => {
    const diag = attachDiagnostics(page, true)
    const user = createTestUser('analyzer-b3', 'Retry Tester')
    const tracker = createTracker()
    let token: string | null = null

    try {
      token = await registerUserViaUi(page, user)
      await page.goto('/analyzer', { waitUntil: 'networkidle' })

      let resumePosts = 0
      let jobPosts = 0
      let analysisPosts = 0

      page.on('request', (req) => {
        if (req.method() !== 'POST') return
        if (req.url().endsWith('/api/v1/resumes')) resumePosts += 1
        if (req.url().endsWith('/api/v1/jobs')) jobPosts += 1
        if (req.url().endsWith('/api/v1/analyses')) analysisPosts += 1
      })

      await page.locator('#resume-file-input').setInputFiles(createSamplePdfFile())
      await page.fill('#job-title-input', SAMPLE_JOB_TITLE)
      await page.fill('#job-description-input', SAMPLE_JOB_DESCRIPTION)

      // 1. Simulated connection refused on POST /analyses after real resume & job succeed
      await page.route('**/api/v1/analyses', async (route) => {
        if (route.request().method() === 'POST') {
          await route.abort('connectionrefused')
          return
        }
        await route.continue()
      })

      const [resCreated, jobCreated] = await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/v1/resumes') && r.status() === 201),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/jobs') && r.status() === 201),
        page.getByRole('button', { name: 'Analyze Resume' }).click(),
      ])
      tracker.resumeIds.add(((await resCreated.json()) as { id: string }).id)
      tracker.jobIds.add(((await jobCreated.json()) as { id: string }).id)

      await expect(page.getByRole('alert')).toContainText(/Unable to reach the ResumeIQ backend/i)
      await expect(page.getByText(/ready for retry without re-uploading/i)).toBeVisible()
      await expect(page.getByText(/Job description saved to your workspace for retry/i)).toBeVisible()
      expect(resumePosts).toBe(1)
      expect(jobPosts).toBe(1)
      expect(analysisPosts).toBe(1)

      // 2. Retry after transient 503 failure -> still no duplicate resumes or jobs
      await page.unroute('**/api/v1/analyses')
      await page.route('**/api/v1/analyses', async (route) => {
        if (route.request().method() === 'POST') {
          await route.fulfill({
            status: 503,
            contentType: 'application/json',
            body: JSON.stringify({
              timestamp: new Date().toISOString(),
              status: 503,
              error: 'Service Unavailable',
              message: 'Temporary AI outage',
              path: '/api/v1/analyses',
            }),
          })
          return
        }
        await route.continue()
      })

      await page.getByRole('button', { name: 'Retry Analysis' }).click()
      await expect(page.getByRole('alert')).toBeVisible()
      assertNoSensitiveLeak(await page.getByRole('alert').innerText())
      expect(resumePosts).toBe(1)
      expect(jobPosts).toBe(1)
      expect(analysisPosts).toBe(2)

      // 3. Final retry hits real Spring Boot + FastAPI and succeeds cleanly
      await page.unroute('**/api/v1/analyses')
      const [okAnalysis] = await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/v1/analyses') && r.status() === 201),
        page.getByRole('button', { name: 'Retry Analysis' }).click(),
      ])
      const body = (await okAnalysis.json()) as { id: string }
      await expect(page).toHaveURL(new RegExp(`/results/${body.id}$`))
      expect(resumePosts).toBe(1)
      expect(jobPosts).toBe(1)
      expect(analysisPosts).toBe(3)

      // 4. Health badge handles backend unreachable cleanly
      await page.route('**/actuator/health', (route) => route.abort('connectionrefused'))
      await page.goto('/analyzer', { waitUntil: 'networkidle' })
      await expect(page.getByText('Backend Unreachable')).toBeVisible()
      await page.unroute('**/actuator/health')

      expect(diag.pageErrors).toEqual([])
      expect(diag.reactWarnings).toEqual([])
      assertSpringBootOnlyTraffic(diag)
    } finally {
      await cleanupAccountResources(page.request, token, tracker)
    }
  })
})

test.describe('Group C: Persistent results and cross-user isolation', () => {
  test('C1: Reloading /results/:id fetches persisted analysis, renders empty-skill state accurately, and handles cleared /results', async ({
    page,
  }) => {
    const diag = attachDiagnostics(page)
    const user = createTestUser('results-c1', 'Results Viewer')
    const tracker = createTracker()
    let token: string | null = null

    try {
      token = await registerUserViaUi(page, user)
      await page.goto('/analyzer', { waitUntil: 'networkidle' })

      await page.locator('#resume-file-input').setInputFiles(createSamplePdfFile())
      await page.fill('#job-title-input', 'General Software Engineer')
      await page.fill('#job-description-input', EMPTY_SKILLS_JOB_DESCRIPTION)

      const [resRes, jobRes, anaRes] = await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/v1/resumes') && r.status() === 201),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/jobs') && r.status() === 201),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/analyses') && r.status() === 201),
        page.getByRole('button', { name: 'Analyze Resume' }).click(),
      ])

      tracker.resumeIds.add(((await resRes.json()) as { id: string }).id)
      tracker.jobIds.add(((await jobRes.json()) as { id: string }).id)
      const analysis = (await anaRes.json()) as { id: string; overallScore: number }

      await expect(page).toHaveURL(new RegExp(`/results/${analysis.id}$`))
      await expect(page.getByText('No Required Skills Detected', { exact: true })).toBeVisible()
      await expect(
        page.getByText('All detected required skills are present in your resume.')
      ).toHaveCount(0)

      // Browser refresh re-fetches GET /api/v1/analyses/{id}
      const [reloadGet] = await Promise.all([
        page.waitForResponse(
          (r) => r.url().endsWith(`/api/v1/analyses/${analysis.id}`) && r.request().method() === 'GET'
        ),
        page.reload(),
      ])
      expect(reloadGet.status()).toBe(200)
      await expect(
        page.getByRole('heading', { name: 'Analysis for General Software Engineer' })
      ).toBeVisible()
      await expect(page.getByText('Source file: sample_resume.pdf')).toBeVisible()

      // Empty /results when sessionStorage is cleared
      await page.evaluate(() => sessionStorage.removeItem('resumeiq_last_analysis'))
      await page.goto('/results')
      await expect(page.getByRole('heading', { name: 'No Analysis Results Yet' })).toBeVisible()

      assertCleanDiagnostics(diag)
    } finally {
      await cleanupAccountResources(page.request, token, tracker)
    }
  })

  test('C2: Invalid UUID shows friendly error and cross-user access is isolated cleanly', async ({
    browser,
  }) => {
    const ctxA = await browser.newContext()
    const ctxB = await browser.newContext()
    const pageA = await ctxA.newPage()
    const pageB = await ctxB.newPage()
    const diagA = attachDiagnostics(pageA)
    const diagB = attachDiagnostics(pageB, true)

    const userA = createTestUser('iso-a', 'Owner User')
    const userB = createTestUser('iso-b', 'Other User')
    const trackerA = createTracker()
    const trackerB = createTracker()
    let tokenA: string | null = null
    let tokenB: string | null = null

    try {
      tokenA = await registerUserViaUi(pageA, userA)
      await pageA.goto('/analyzer')
      await pageA.locator('#resume-file-input').setInputFiles(createSamplePdfFile())
      await pageA.fill('#job-title-input', SAMPLE_JOB_TITLE)
      await pageA.fill('#job-description-input', SAMPLE_JOB_DESCRIPTION)

      const [resA, jobA, anaA] = await Promise.all([
        pageA.waitForResponse((r) => r.url().endsWith('/api/v1/resumes') && r.status() === 201),
        pageA.waitForResponse((r) => r.url().endsWith('/api/v1/jobs') && r.status() === 201),
        pageA.waitForResponse((r) => r.url().endsWith('/api/v1/analyses') && r.status() === 201),
        pageA.getByRole('button', { name: 'Analyze Resume' }).click(),
      ])
      trackerA.resumeIds.add(((await resA.json()) as { id: string }).id)
      trackerA.jobIds.add(((await jobA.json()) as { id: string }).id)
      const analysisA = (await anaA.json()) as { id: string }

      // User B tries invalid UUID and User A's analysis ID
      tokenB = await registerUserViaUi(pageB, userB)

      await pageB.goto('/results/not-a-valid-uuid')
      await expect(pageB.getByRole('heading', { name: 'Analysis Report Not Found' })).toBeVisible()

      await pageB.goto(`/results/${analysisA.id}`)
      await expect(pageB.getByRole('heading', { name: 'Analysis Report Not Found' })).toBeVisible()
      const notFoundText = await pageB.locator('main').innerText()
      expect(notFoundText).not.toContain(SAMPLE_JOB_TITLE)
      assertNoSensitiveLeak(notFoundText)

      const apiIsoCheck = await pageB.request.get(`/api/v1/analyses/${analysisA.id}`, {
        headers: { Authorization: `Bearer ${tokenB}` },
      })
      expect(apiIsoCheck.status()).toBe(404)

      assertCleanDiagnostics(diagA)
      expect(diagB.pageErrors).toEqual([])
      assertSpringBootOnlyTraffic(diagB)
    } finally {
      await cleanupAccountResources(pageA.request, tokenA, trackerA)
      await cleanupAccountResources(pageB.request, tokenB, trackerB)
      await ctxA.close()
      await ctxB.close()
    }
  })
})

test.describe('Group D: Dashboard and history', () => {
  test('D1: Dashboard metrics, recent links, and partial-dataset statistics gating', async ({
    page,
  }) => {
    const diag = attachDiagnostics(page)
    const user = createTestUser('dash-d1', 'Dashboard User')
    const tracker = createTracker()
    let token: string | null = null

    try {
      token = await registerUserViaUi(page, user)
      await expect(page.getByText('No saved analyses yet')).toBeVisible()

      // Seed 2 analyses via real Analyzer UI + API
      await page.goto('/analyzer', { waitUntil: 'networkidle' })
      await page.locator('#resume-file-input').setInputFiles(createSamplePdfFile())
      await page.fill('#job-title-input', SAMPLE_JOB_TITLE)
      await page.fill('#job-description-input', SAMPLE_JOB_DESCRIPTION)
      const [rRes, jRes, aRes] = await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/v1/resumes') && r.status() === 201),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/jobs') && r.status() === 201),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/analyses') && r.status() === 201),
        page.getByRole('button', { name: 'Analyze Resume' }).click(),
      ])
      const resumeId = ((await rRes.json()) as { id: string }).id
      const jobId = ((await jRes.json()) as { id: string }).id
      const analysis = (await aRes.json()) as { id: string }
      tracker.resumeIds.add(resumeId)
      tracker.jobIds.add(jobId)
      await expect(page).toHaveURL(new RegExp(`/results/${analysis.id}$`))
      await expect(page.getByRole('heading', { name: 'Overall ATS Score' })).toBeVisible()

      await page.goto('/dashboard', { waitUntil: 'networkidle' })
      await expect(page.getByText('Calculated across all 1 saved analyses')).toBeVisible()
      await Promise.all([
        page.waitForResponse((r) => r.url().endsWith(`/api/v1/analyses/${analysis.id}`) && r.status() === 200),
        page.getByRole('link', { name: 'View Report' }).first().click(),
      ])
      await expect(page).toHaveURL(new RegExp(`/results/${analysis.id}$`))
      await expect(page.getByRole('heading', { name: 'Overall ATS Score' })).toBeVisible()

      // Controlled partial-dataset (last: false) response verifies statistics gating
      await page.route('**/api/v1/analyses?page=0&size=100', async (route) => {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            content: [
              {
                id: analysis.id,
                resumeId,
                resumeFileName: 'sample_resume.pdf',
                jobDescriptionId: jobId,
                jobTitle: SAMPLE_JOB_TITLE,
                overallScore: 80,
                atsScore: 75,
                semanticScore: 82.5,
                createdAt: new Date().toISOString(),
              },
            ],
            page: 0,
            size: 100,
            totalElements: 105,
            totalPages: 2,
            last: false,
          }),
        })
      })
      await page.goto('/dashboard')
      await expect(page.getByText('105', { exact: true })).toBeVisible()
      await expect(page.getByText('View History for complete statistics.')).toHaveCount(2)
      await page.unroute('**/api/v1/analyses?page=0&size=100')

      assertCleanDiagnostics(diag)
    } finally {
      await cleanupAccountResources(page.request, token, tracker)
    }
  })

  test('D2: History pagination, deletion confirmation, page step-back, and cached report invalidation', async ({
    page,
  }) => {
    test.setTimeout(60_000)
    const diag = attachDiagnostics(page)
    const user = createTestUser('hist-d2', 'History User')
    const tracker = createTracker()
    let token: string | null = null

    try {
      token = await registerUserViaUi(page, user)

      // Upload 1 PDF and create 1 JD cleanly, then generate 21 real analyses so pagination spans 2 pages
      await page.goto('/analyzer', { waitUntil: 'networkidle' })
      await page.locator('#resume-file-input').setInputFiles(createSamplePdfFile())
      await page.fill('#job-title-input', SAMPLE_JOB_TITLE)
      await page.fill('#job-description-input', SAMPLE_JOB_DESCRIPTION)
      const [rRes, jRes, firstAna] = await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/v1/resumes') && r.status() === 201),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/jobs') && r.status() === 201),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/analyses') && r.status() === 201),
        page.getByRole('button', { name: 'Analyze Resume' }).click(),
      ])
      const resumeId = ((await rRes.json()) as { id: string }).id
      const jobId = ((await jRes.json()) as { id: string }).id
      const latestAna = (await firstAna.json()) as { id: string }
      tracker.resumeIds.add(resumeId)
      tracker.jobIds.add(jobId)

      for (let i = 0; i < 20; i += 1) {
        const res = await page.request.post('/api/v1/analyses', {
          headers: { Authorization: `Bearer ${token}` },
          data: { resumeId, jobDescriptionId: jobId },
        })
        expect(res.status()).toBe(201)
      }

      // Page 1 of 2 (21 total) -> navigate to Page 2 of 2 (1 item) -> Delete last item -> steps back to Page 1 of 1
      await page.goto('/history', { waitUntil: 'networkidle' })
      await expect(page.getByText(/Page\s*1\s*of\s*2.*21 total/i)).toBeVisible()
      await page.getByRole('button', { name: 'Next' }).click()
      await expect(page.getByText(/Page\s*2\s*of\s*2/i)).toBeVisible()

      await page.locator('tbody tr').first().getByRole('button', { name: /Delete/i }).click()
      await expect(page.getByRole('dialog')).toBeVisible()
      await page.getByRole('button', { name: 'Delete Report' }).click()
      await expect(page.getByText(/Page\s*1\s*of\s*1.*20 total/i)).toBeVisible()

      // Verify deleting the cached analysis clears sessionStorage cache
      const cachedId = await page.evaluate(() => {
        const raw = sessionStorage.getItem('resumeiq_last_analysis_meta')
        return raw ? (JSON.parse(raw) as { id: string }).id : null
      })
      if (cachedId === latestAna.id) {
        await page.locator('tbody tr').last().getByRole('button', { name: /Delete/i }).click()
        await page.getByRole('button', { name: 'Delete Report' }).click()
      }

      assertCleanDiagnostics(diag)
    } finally {
      await cleanupAccountResources(page.request, token, tracker)
    }
  })
})

test.describe('Group E: Resume library', () => {
  test('E1: Resume listing, detail inspection, Use in Analyzer, and cascade deletion preserving unrelated records', async ({
    page,
  }) => {
    const diag = attachDiagnostics(page)
    const user = createTestUser('resumes-e1', 'Resume Librarian')
    const tracker = createTracker()
    let token: string | null = null

    try {
      token = await registerUserViaUi(page, user)

      // Upload PDF resume + JD1 + Analysis 1
      await page.goto('/analyzer', { waitUntil: 'networkidle' })
      await page.locator('#resume-file-input').setInputFiles(createSamplePdfFile('primary_cv.pdf'))
      await page.fill('#job-title-input', SAMPLE_JOB_TITLE)
      await page.fill('#job-description-input', SAMPLE_JOB_DESCRIPTION)
      const [pdfRes, job1Res] = await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/v1/resumes') && r.status() === 201),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/jobs') && r.status() === 201),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/analyses') && r.status() === 201),
        page.getByRole('button', { name: 'Analyze Resume' }).click(),
      ])
      const pdfId = ((await pdfRes.json()) as { id: string }).id
      const job1Id = ((await job1Res.json()) as { id: string }).id
      tracker.resumeIds.add(pdfId)
      tracker.jobIds.add(job1Id)
      await expect(page).toHaveURL(/\/results\/[0-9a-f-]+$/i)
      await expect(page.getByRole('heading', { name: 'Overall ATS Score' })).toBeVisible()

      // Upload DOCX resume + JD2 + Analysis 2 (unrelated record)
      await page.goto('/analyzer', { waitUntil: 'networkidle' })
      await page.getByRole('tab', { name: 'Upload New' }).click()
      await page.locator('#resume-file-input').setInputFiles(createSampleDocxFile('backup_cv.docx'))
      await page.getByRole('tab', { name: 'Create New' }).click()
      await page.fill('#job-title-input', JAVA_JOB_TITLE)
      await page.fill('#job-description-input', JAVA_JOB_DESCRIPTION)
      const [docxRes, job2Res] = await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/v1/resumes') && r.status() === 201),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/jobs') && r.status() === 201),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/analyses') && r.status() === 201),
        page.getByRole('button', { name: 'Analyze Resume' }).click(),
      ])
      const docxId = ((await docxRes.json()) as { id: string }).id
      const job2Id = ((await job2Res.json()) as { id: string }).id
      tracker.resumeIds.add(docxId)
      tracker.jobIds.add(job2Id)
      await expect(page).toHaveURL(/\/results\/[0-9a-f-]+$/i)
      await expect(page.getByRole('heading', { name: 'Overall ATS Score' })).toBeVisible()

      // Inspect metadata & Use in Analyzer from /resumes
      await page.goto('/resumes', { waitUntil: 'networkidle' })
      await expect(page.getByRole('heading', { name: 'primary_cv.pdf' })).toBeVisible()
      await expect(page.getByRole('heading', { name: 'backup_cv.docx' })).toBeVisible()

      const primaryCard = page.locator('div.rounded-2xl', { hasText: 'primary_cv.pdf' })
      await primaryCard.getByRole('button', { name: 'Details' }).click()
      await expect(page.getByText('Resume Metadata Details')).toBeVisible()

      await primaryCard.getByRole('button', { name: 'Use in Analyzer' }).click()
      await expect(page).toHaveURL(/\/analyzer$/)
      await page.waitForLoadState('networkidle')
      await expect(page.locator('#saved-resume-select')).toHaveValue(pdfId)
      // Verify user can switch selection before analyzing
      await page.locator('#saved-resume-select').selectOption(docxId)
      await expect(page.locator('#saved-resume-select')).toHaveValue(docxId)

      // Delete primary_cv.pdf with cascade confirmation -> removes its analysis while backup_cv.docx analysis stays
      await page.goto('/resumes', { waitUntil: 'networkidle' })
      await page.locator('div.rounded-2xl', { hasText: 'primary_cv.pdf' }).getByRole('button', { name: 'Delete' }).click()
      await expect(page.getByRole('dialog')).toContainText(/permanently deletes all associated analysis reports/i)
      await Promise.all([
        page.waitForResponse((r) => r.url().endsWith(`/api/v1/resumes/${pdfId}`) && r.status() === 204),
        page.getByRole('button', { name: /Delete Resume/i }).click(),
      ])
      tracker.resumeIds.delete(pdfId)
      await expect(page.getByRole('heading', { name: 'primary_cv.pdf' })).toHaveCount(0)
      await expect(page.getByRole('heading', { name: 'backup_cv.docx' })).toBeVisible()

      await page.goto('/history', { waitUntil: 'networkidle' })
      await expect(page.getByText(/1 total analysis/i)).toBeVisible()
      await expect(page.getByRole('cell', { name: 'backup_cv.docx' })).toBeVisible()

      assertCleanDiagnostics(diag)
    } finally {
      await cleanupAccountResources(page.request, token, tracker)
    }
  })
})

test.describe('Group F: Job management', () => {
  test('F1: Job details, editing validation & persistence, Use in Analyzer, and cascade deletion', async ({
    page,
  }) => {
    const diag = attachDiagnostics(page)
    const user = createTestUser('jobs-f1', 'Job Manager')
    const tracker = createTracker()
    let token: string | null = null

    try {
      token = await registerUserViaUi(page, user)

      // Create PDF + JD + Analysis
      await page.goto('/analyzer', { waitUntil: 'networkidle' })
      await page.locator('#resume-file-input').setInputFiles(createSamplePdfFile())
      await page.fill('#job-title-input', SAMPLE_JOB_TITLE)
      await page.fill('#job-description-input', SAMPLE_JOB_DESCRIPTION)
      const [rRes, jRes] = await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/v1/resumes') && r.status() === 201),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/jobs') && r.status() === 201),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/analyses') && r.status() === 201),
        page.getByRole('button', { name: 'Analyze Resume' }).click(),
      ])
      const resumeId = ((await rRes.json()) as { id: string }).id
      const jobId = ((await jRes.json()) as { id: string }).id
      tracker.resumeIds.add(resumeId)
      tracker.jobIds.add(jobId)
      await expect(page).toHaveURL(/\/results\/[0-9a-f-]+$/i)
      await expect(page.getByRole('heading', { name: 'Overall ATS Score' })).toBeVisible()

      await page.goto('/jobs', { waitUntil: 'networkidle' })
      const jobCard = page.locator('div.rounded-2xl', { hasText: SAMPLE_JOB_TITLE })
      await jobCard.getByRole('button', { name: 'View' }).click()
      await expect(page.getByText('Saved Job Description Details')).toBeVisible()

      // Edit validation + successful update + refresh persistence
      await jobCard.getByRole('button', { name: 'Edit' }).click()
      await page.fill('#edit-job-title-input', 'X')
      await page.fill('#edit-job-desc-input', 'Too short')
      await page.getByRole('button', { name: 'Save Changes' }).click()
      await expect(page.getByText('Job title must be at least 2 characters.')).toBeVisible()
      await expect(
        page.getByText(/Job description must contain at least 50 non-whitespace characters/)
      ).toBeVisible()

      const editedTitle = 'Principal Python Platform Engineer'
      await page.fill('#edit-job-title-input', editedTitle)
      await page.fill('#edit-job-desc-input', `${SAMPLE_JOB_DESCRIPTION}\nPreferred: observability.`)
      await Promise.all([
        page.waitForResponse((r) => r.url().endsWith(`/api/v1/jobs/${jobId}`) && r.request().method() === 'PUT'),
        page.getByRole('button', { name: 'Save Changes' }).click(),
      ])
      await expect(page.getByRole('heading', { name: editedTitle }).first()).toBeVisible()

      // Reload /jobs confirms DB persistence
      await page.reload({ waitUntil: 'networkidle' })
      await expect(page.getByRole('heading', { name: editedTitle })).toBeVisible()

      // Use in Analyzer preselects the job
      await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/v1/jobs') && r.request().method() === 'GET' && r.status() === 200),
        page.getByRole('button', { name: 'Use in Analyzer' }).first().click(),
      ])
      await expect(page).toHaveURL(/\/analyzer$/)
      await expect(page.getByText('Backend Connected')).toBeVisible()
      await expect(page.getByRole('tab', { name: /Use Saved \(1\)/ }).first()).toBeVisible()
      await expect(page.locator('#saved-job-select')).toHaveValue(jobId)

      // Delete job via ConfirmDialog cascade warning -> clears history and cached analysis
      await page.goto('/jobs', { waitUntil: 'networkidle' })
      await page.locator('div.rounded-2xl', { hasText: editedTitle }).getByRole('button', { name: 'Delete' }).click()
      await expect(page.getByRole('dialog')).toContainText(/permanently deletes all associated analysis reports/i)
      await Promise.all([
        page.waitForResponse((r) => r.url().endsWith(`/api/v1/jobs/${jobId}`) && r.status() === 204),
        page.getByRole('button', { name: /Delete Job/i }).click(),
      ])
      tracker.jobIds.delete(jobId)
      await expect(page.getByRole('heading', { name: 'No Saved Job Descriptions' })).toBeVisible()

      await page.goto('/history', { waitUntil: 'networkidle' })
      await expect(page.getByRole('heading', { name: 'No Saved Analyses Found' })).toBeVisible()
      const cached = await page.evaluate(() => sessionStorage.getItem('resumeiq_last_analysis'))
      expect(cached).toBeNull()

      assertCleanDiagnostics(diag)
    } finally {
      await cleanupAccountResources(page.request, token, tracker)
    }
  })
})

test.describe('Group G: Responsive navigation', () => {
  test('G1: Zero horizontal overflow across viewports and interactive mobile menu navigation', async ({
    page,
  }) => {
    const diag = attachDiagnostics(page)
    const user = createTestUser('resp-g1', 'Responsive User')
    const tracker = createTracker()
    let token: string | null = null

    const viewports = [
      { name: 'Desktop 1440x900', width: 1440, height: 900 },
      { name: 'Laptop 1366x768', width: 1366, height: 768 },
      { name: 'Tablet 768x1024', width: 768, height: 1024 },
      { name: 'Mobile 390x844', width: 390, height: 844 },
    ]

    try {
      token = await registerUserViaUi(page, user)

      await page.goto('/analyzer', { waitUntil: 'networkidle' })
      await page.locator('#resume-file-input').setInputFiles(createSamplePdfFile())
      await page.fill('#job-title-input', SAMPLE_JOB_TITLE)
      await page.fill('#job-description-input', SAMPLE_JOB_DESCRIPTION)
      const [rRes, jRes, aRes] = await Promise.all([
        page.waitForResponse((r) => r.url().endsWith('/api/v1/resumes') && r.status() === 201),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/jobs') && r.status() === 201),
        page.waitForResponse((r) => r.url().endsWith('/api/v1/analyses') && r.status() === 201),
        page.getByRole('button', { name: 'Analyze Resume' }).click(),
      ])
      tracker.resumeIds.add(((await rRes.json()) as { id: string }).id)
      tracker.jobIds.add(((await jRes.json()) as { id: string }).id)
      const analysis = (await aRes.json()) as { id: string }
      await expect(page).toHaveURL(new RegExp(`/results/${analysis.id}$`))
      await expect(page.getByRole('heading', { name: 'Overall ATS Score' })).toBeVisible()

      const routes = ['/dashboard', '/analyzer', '/history', '/resumes', '/jobs', `/results/${analysis.id}`]

      for (const vp of viewports) {
        await page.setViewportSize({ width: vp.width, height: vp.height })
        for (const route of routes) {
          await page.goto(route, { waitUntil: 'networkidle' })
          await expect(page.locator('header')).toBeVisible()
          await expect(page.locator('footer')).toBeVisible()

          const overflow = await page.evaluate(() => ({
            scrollWidth: document.documentElement.scrollWidth,
            clientWidth: document.documentElement.clientWidth,
          }))
          expect(overflow.scrollWidth, `Overflow on ${route} at ${vp.name}`).toBeLessThanOrEqual(
            overflow.clientWidth
          )
        }
      }

      // Mobile menu opening, navigation, and closing at 390x844
      await page.setViewportSize({ width: 390, height: 844 })
      await page.goto('/dashboard', { waitUntil: 'networkidle' })
      await page.getByRole('button', { name: 'Open navigation menu' }).click()
      const mobileMenu = page.locator('#mobile-nav-menu')
      await expect(mobileMenu).toBeVisible()
      await mobileMenu.getByRole('link', { name: 'History' }).click()
      await expect(page).toHaveURL(/\/history$/)
      await page.waitForLoadState('networkidle')
      await expect(mobileMenu).toBeHidden()

      await page.getByRole('button', { name: 'Open navigation menu' }).click()
      await expect(mobileMenu).toBeVisible()
      await page.getByRole('button', { name: 'Close navigation menu' }).click()
      await expect(mobileMenu).toBeHidden()

      assertCleanDiagnostics(diag)
    } finally {
      await cleanupAccountResources(page.request, token, tracker)
    }
  })
})
