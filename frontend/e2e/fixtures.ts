import { expect, type APIRequestContext, type Page } from '@playwright/test'
import { Buffer } from 'node:buffer'

export interface UploadFileFixture {
  name: string
  mimeType: string
  buffer: Buffer
}

export interface TestUserCredentials {
  name: string
  email: string
  password: string
}

export interface CleanupTracker {
  resumeIds: Set<string>
  jobIds: Set<string>
}

export const SAMPLE_RESUME_LINES = [
  'Alex Mercer',
  'alex.mercer@example.com | +1-555-019-2834',
  '',
  'Summary',
  'Senior Software Engineer with 6+ years building scalable backend APIs, microservices, and cloud systems.',
  '',
  'Skills',
  'Python, FastAPI, Java, Spring Boot, PostgreSQL, Docker, AWS, Kubernetes, Redis, Git, pytest, CI/CD, SQL',
  '',
  'Experience',
  'Senior Software Engineer - Acme Cloud (2021 - Present)',
  '- Built high-throughput REST APIs in FastAPI and PostgreSQL reducing P95 latency by 35%.',
  '- Containerized Python and Java microservices with Docker and deployed on Kubernetes across AWS.',
  '- Automated pytest CI/CD regression pipelines and Redis caching layers.',
  '',
  'Education',
  'B.S. in Computer Science - State University (2019)',
]

export const SAMPLE_JOB_TITLE = 'Senior Python Backend Engineer'
export const SAMPLE_JOB_DESCRIPTION = [
  'We are hiring a Senior Python Backend Engineer to build scalable distributed services.',
  'Required skills: Python, FastAPI, PostgreSQL, Docker, AWS, Kubernetes, Redis, Git, pytest, and CI/CD.',
  'Preferred qualifications: Microservices architecture, SQL optimization, and automated testing.',
].join('\n')

export const JAVA_JOB_TITLE = 'Senior Java Developer'
export const JAVA_JOB_DESCRIPTION = [
  'Requirements:',
  '5+ years experience with Java, Spring Boot, PostgreSQL, SQL, Docker, REST APIs, and Git.',
  'Preferred:',
  'Experience with Kubernetes, AWS, and Microservices.',
].join('\n')

export const EMPTY_SKILLS_JOB_DESCRIPTION =
  'We are looking for a dedicated software engineer to collaborate across engineering teams, write clean maintainable code, participate in reviews, and support releases.'

export function uniqueEmail(prefix: string): string {
  const rand = Math.random().toString(36).slice(2, 8)
  return `e2e.${prefix}.${Date.now()}.${rand}@example.com`
}

export function createTestUser(prefix: string, name = 'E2E Test User'): TestUserCredentials {
  return {
    name,
    email: uniqueEmail(prefix),
    password: 'StrongPassword123',
  }
}

function escapePdfText(text: string): string {
  return text.replace(/\\/g, '\\\\').replace(/\(/g, '\\(').replace(/\)/g, '\\)')
}

/**
 * Generates a valid multi-line PDF 1.4 document with Helvetica font and exact xref offsets
 * that passes FileStorageService magic-byte checks and pdfplumber/PyPDF2 extraction.
 */
export function buildPdfBuffer(lines: string[]): Buffer {
  const textOps = ['BT', '/F1 11 Tf', '50 760 Td', '14 TL']
  for (const line of lines) {
    if (line.trim().length === 0) {
      textOps.push('T*')
    } else {
      textOps.push(`(${escapePdfText(line)}) Tj T*`)
    }
  }
  textOps.push('ET')
  const streamContent = textOps.join('\n')
  const streamLen = Buffer.byteLength(streamContent, 'latin1')

  const objects = [
    '1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n',
    '2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n',
    '3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>\nendobj\n',
    `4 0 obj\n<< /Length ${streamLen} >>\nstream\n${streamContent}\nendstream\nendobj\n`,
    '5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n',
  ]

  const chunks: string[] = ['%PDF-1.4\n']
  const offsets: number[] = [0]
  let currentOffset = Buffer.byteLength(chunks[0], 'latin1')

  for (const obj of objects) {
    offsets.push(currentOffset)
    chunks.push(obj)
    currentOffset += Buffer.byteLength(obj, 'latin1')
  }

  const xrefOffset = currentOffset
  const xrefLines = [`xref\n0 ${objects.length + 1}\n`, '0000000000 65535 f \n']
  for (let i = 1; i < offsets.length; i += 1) {
    xrefLines.push(`${String(offsets[i]).padStart(10, '0')} 00000 n \n`)
  }
  xrefLines.push(
    `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefOffset}\n%%EOF\n`
  )
  chunks.push(xrefLines.join(''))

  return Buffer.from(chunks.join(''), 'latin1')
}

const CRC_TABLE = (() => {
  const table = new Uint32Array(256)
  for (let i = 0; i < 256; i += 1) {
    let c = i
    for (let j = 0; j < 8; j += 1) {
      c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
    }
    table[i] = c >>> 0
  }
  return table
})()

function crc32(buf: Buffer): number {
  let crc = 0xffffffff
  for (let i = 0; i < buf.length; i += 1) {
    crc = CRC_TABLE[(crc ^ buf[i]) & 0xff] ^ (crc >>> 8)
  }
  return (crc ^ 0xffffffff) >>> 0
}

function escapeXml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;')
}

/**
 * Generates a valid uncompressed ZIP (DOCX OOXML) containing [Content_Types].xml,
 * _rels/.rels, and word/document.xml with proper CRC-32 headers.
 */
export function buildDocxBuffer(paragraphs: string[]): Buffer {
  const bodyXml = paragraphs
    .map((line) => `<w:p><w:r><w:t>${escapeXml(line)}</w:t></w:r></w:p>`)
    .join('')

  const documentXml =
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">' +
    `<w:body>${bodyXml}</w:body></w:document>`

  const contentTypesXml =
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">' +
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' +
    '<Default Extension="xml" ContentType="application/xml"/>' +
    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>' +
    '</Types>'

  const relsXml =
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' +
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>' +
    '</Relationships>'

  const entries = [
    { name: '[Content_Types].xml', data: Buffer.from(contentTypesXml, 'utf-8') },
    { name: '_rels/.rels', data: Buffer.from(relsXml, 'utf-8') },
    { name: 'word/document.xml', data: Buffer.from(documentXml, 'utf-8') },
  ]

  const localParts: Buffer[] = []
  const centralParts: Buffer[] = []
  let offset = 0

  for (const entry of entries) {
    const nameBuf = Buffer.from(entry.name, 'utf-8')
    const crc = crc32(entry.data)
    const size = entry.data.length

    const localHeader = Buffer.alloc(30)
    localHeader.writeUInt32LE(0x04034b50, 0)
    localHeader.writeUInt16LE(20, 4) // version needed
    localHeader.writeUInt16LE(0, 6) // flags
    localHeader.writeUInt16LE(0, 8) // STORE (no compression)
    localHeader.writeUInt16LE(0, 10)
    localHeader.writeUInt16LE(0, 12)
    localHeader.writeUInt32LE(crc, 14)
    localHeader.writeUInt32LE(size, 18)
    localHeader.writeUInt32LE(size, 22)
    localHeader.writeUInt16LE(nameBuf.length, 26)
    localHeader.writeUInt16LE(0, 28)

    localParts.push(localHeader, nameBuf, entry.data)

    const centralHeader = Buffer.alloc(46)
    centralHeader.writeUInt32LE(0x02014b50, 0)
    centralHeader.writeUInt16LE(20, 4)
    centralHeader.writeUInt16LE(20, 6)
    centralHeader.writeUInt16LE(0, 8)
    centralHeader.writeUInt16LE(0, 10)
    centralHeader.writeUInt16LE(0, 12)
    centralHeader.writeUInt16LE(0, 14)
    centralHeader.writeUInt32LE(crc, 16)
    centralHeader.writeUInt32LE(size, 20)
    centralHeader.writeUInt32LE(size, 24)
    centralHeader.writeUInt16LE(nameBuf.length, 28)
    centralHeader.writeUInt16LE(0, 30)
    centralHeader.writeUInt16LE(0, 32)
    centralHeader.writeUInt16LE(0, 34)
    centralHeader.writeUInt16LE(0, 36)
    centralHeader.writeUInt32LE(0, 38)
    centralHeader.writeUInt32LE(offset, 42)

    centralParts.push(centralHeader, nameBuf)
    offset += localHeader.length + nameBuf.length + size
  }

  const centralSize = centralParts.reduce((sum, b) => sum + b.length, 0)
  const eocd = Buffer.alloc(22)
  eocd.writeUInt32LE(0x06054b50, 0)
  eocd.writeUInt16LE(0, 4)
  eocd.writeUInt16LE(0, 6)
  eocd.writeUInt16LE(entries.length, 8)
  eocd.writeUInt16LE(entries.length, 10)
  eocd.writeUInt32LE(centralSize, 12)
  eocd.writeUInt32LE(offset, 16)
  eocd.writeUInt16LE(0, 20)

  return Buffer.concat([...localParts, ...centralParts, eocd])
}

export function createSamplePdfFile(name = 'sample_resume.pdf'): UploadFileFixture {
  return {
    name,
    mimeType: 'application/pdf',
    buffer: buildPdfBuffer(SAMPLE_RESUME_LINES),
  }
}

export function createSampleDocxFile(name = 'sample_resume.docx'): UploadFileFixture {
  return {
    name,
    mimeType: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    buffer: buildDocxBuffer(SAMPLE_RESUME_LINES),
  }
}

export function createInvalidTxtFile(): UploadFileFixture {
  return {
    name: 'invalid_resume.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('Plain text resume file that should be rejected.', 'utf-8'),
  }
}

export interface Diagnostics {
  consoleErrors: string[]
  reactWarnings: string[]
  pageErrors: string[]
  unexpectedHttpErrors: string[]
  failedRequests: string[]
  directFastApiRequests: string[]
  apiKeyHeadersSent: string[]
  protectedBearerRequests: string[]
}

export function attachDiagnostics(page: Page, allowHttpFailure = false): Diagnostics {
  const diag: Diagnostics = {
    consoleErrors: [],
    reactWarnings: [],
    pageErrors: [],
    unexpectedHttpErrors: [],
    failedRequests: [],
    directFastApiRequests: [],
    apiKeyHeadersSent: [],
    protectedBearerRequests: [],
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

  page.on('request', (req) => {
    const url = req.url()
    if (url.includes(':8000') || url.includes('/api/v1/analyze/full')) {
      diag.directFastApiRequests.push(`${req.method()} ${url}`)
    }
    if (req.headers()['x-api-key']) {
      diag.apiKeyHeadersSent.push(`${req.method()} ${url}`)
    }
    if (
      /\/api\/v1\/(resumes|jobs|analyses)/.test(url) &&
      req.headers()['authorization']?.startsWith('Bearer ')
    ) {
      diag.protectedBearerRequests.push(`${req.method()} ${url}`)
    }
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

export function assertCleanDiagnostics(diag: Diagnostics): void {
  expect(diag.pageErrors, 'Uncaught page errors').toEqual([])
  expect(diag.consoleErrors, 'Console errors').toEqual([])
  expect(diag.reactWarnings, 'React warnings').toEqual([])
  expect(diag.unexpectedHttpErrors, 'Unexpected HTTP >=400 responses').toEqual([])
  expect(diag.failedRequests, 'Unexpected failed network requests').toEqual([])
  expect(diag.directFastApiRequests, 'Frontend must never call FastAPI directly').toEqual([])
  expect(diag.apiKeyHeadersSent, 'Frontend must never send X-API-Key').toEqual([])
}

export function assertSpringBootOnlyTraffic(diag: Diagnostics): void {
  expect(diag.directFastApiRequests, 'Frontend must never call FastAPI directly').toEqual([])
  expect(diag.apiKeyHeadersSent, 'Frontend must never send X-API-Key').toEqual([])
}

export function assertNoSensitiveLeak(bodyText: string): void {
  expect(bodyText).not.toContain('Traceback')
  expect(bodyText).not.toContain('C:\\Users')
  expect(bodyText).not.toContain('internal-dev-key')
  expect(bodyText).not.toMatch(/\bundefined\b/)
  expect(bodyText).not.toMatch(/\bNaN\b/)
}

export function createTracker(): CleanupTracker {
  return { resumeIds: new Set<string>(), jobIds: new Set<string>() }
}

export async function registerUserViaUi(
  page: Page,
  user: TestUserCredentials
): Promise<string> {
  await page.goto('/register')
  await page.fill('#register-name', user.name)
  await page.fill('#register-email', user.email)
  await page.fill('#register-password', user.password)
  await page.fill('#register-confirm-password', user.password)

  const [res] = await Promise.all([
    page.waitForResponse((r) => r.url().endsWith('/api/v1/auth/register') && r.request().method() === 'POST'),
    page.getByRole('button', { name: 'Create Account' }).click(),
  ])
  expect(res.status()).toBe(201)
  await expect(page).toHaveURL(/\/dashboard$/)
  await page.waitForLoadState('networkidle')

  const token = await page.evaluate(() => sessionStorage.getItem('resumeiq_access_token'))
  expect(token).toBeTruthy()
  return token!
}

export async function registerUserViaApi(
  request: APIRequestContext,
  user: TestUserCredentials
): Promise<string> {
  const res = await request.post('/api/v1/auth/register', { data: user })
  expect(res.status()).toBe(201)
  const body = (await res.json()) as { accessToken: string }
  return body.accessToken
}

/**
 * Cleans up all resumes (removing disk binaries and cascading associated analyses)
 * and job descriptions created by a synthetic test account via authenticated REST APIs.
 */
export async function cleanupAccountResources(
  request: APIRequestContext,
  token: string | null | undefined,
  tracker?: CleanupTracker
): Promise<void> {
  if (!token) return
  const headers = { Authorization: `Bearer ${token}` }

  try {
    const resumesRes = await request.get('/api/v1/resumes', { headers })
    if (resumesRes.ok()) {
      const list = (await resumesRes.json()) as Array<{ id: string }>
      for (const item of list) {
        tracker?.resumeIds.add(item.id)
      }
    }
  } catch {
    // Best-effort discovery before tracked cleanup
  }

  for (const resumeId of tracker?.resumeIds ?? []) {
    try {
      await request.delete(`/api/v1/resumes/${resumeId}`, { headers })
    } catch {
      // Ignore already-deleted resources
    }
  }

  try {
    const jobsRes = await request.get('/api/v1/jobs', { headers })
    if (jobsRes.ok()) {
      const list = (await jobsRes.json()) as Array<{ id: string }>
      for (const item of list) {
        tracker?.jobIds.add(item.id)
      }
    }
  } catch {
    // Best-effort discovery before tracked cleanup
  }

  for (const jobId of tracker?.jobIds ?? []) {
    try {
      await request.delete(`/api/v1/jobs/${jobId}`, { headers })
    } catch {
      // Ignore already-deleted resources
    }
  }
}
