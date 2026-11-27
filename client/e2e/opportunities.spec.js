import { expect, test } from '@playwright/test'

test('Opportunities is available and the removed modules are absent from navigation', async ({ page }) => {
  await page.goto('/')

  const navigation = page.locator('aside nav')
  await expect(navigation.getByRole('link', { name: 'Opportunities' })).toBeVisible()
  await expect(navigation.getByRole('link')).toHaveCount(3)
  await expect(navigation.getByText('Mock interview')).toHaveCount(0)
  await expect(navigation.getByText('Skill tests')).toHaveCount(0)
  await expect(navigation.getByText('Mentorship')).toHaveCount(0)
  await expect(navigation.getByText('Explore')).toHaveCount(0)

  await navigation.getByRole('link', { name: 'Opportunities' }).click()
  await expect(page.getByRole('heading', { name: /Find a role that fits/ })).toBeVisible()
  await expect(page.getByLabel('Email')).toBeVisible()
  await expect(page.getByText(/dry-run only/i)).toBeVisible()
})

test('tracking a job is explicitly dry-run and never submits it', async ({ page }) => {
  const job = {
    id: 'job-1',
    source: 'Public listing',
    title: 'Frontend Engineer',
    company: 'Example Co',
    location: 'Remote',
    link: 'https://example.com/jobs/1',
    description: 'Build accessible web applications.',
    matchScore: 87,
  }

  let signupPayload
  let signupUrl
  await page.route('**/auth/v1/signup**', (route) => {
    signupPayload = route.request().postDataJSON()
    signupUrl = route.request().url()
    return route.fulfill({ json: {
      access_token: 'test-token',
      token_type: 'bearer',
      expires_in: 3600,
      refresh_token: 'test-refresh-token',
      user: {
        id: 'user-1',
        aud: 'authenticated',
        role: 'authenticated',
        email: 'test@example.com',
        app_metadata: { provider: 'email', providers: ['email'] },
        user_metadata: { name: 'Test User' },
        identities: [],
        created_at: '2025-01-01T00:00:00Z',
      },
    } })
  })
  await page.route('**/api/auth/me', (route) => route.fulfill({
    json: { user: { id: 'user-1', name: 'Test User', email: 'test@example.com', hasResume: true } },
  }))
  await page.route('**/api/jobs', (route) => route.fulfill({
    json: { jobs: [job], stats: { totalApplied: 0, jobsFoundToday: 1 } },
  }))
  await page.route('**/api/applications', (route) => route.fulfill({ json: { applications: [] } }))

  let trackingPayload
  await page.route('**/api/applications/track', async (route) => {
    trackingPayload = route.request().postDataJSON()
    await route.fulfill({
      json: {
        application: {
          id: 'application-1',
          jobId: job.id,
          jobTitle: job.title,
          company: job.company,
          source: job.source,
          jobLink: job.link,
          status: 'Pending',
          message: 'Dry-run only: this job was added to your application tracker. No application was submitted.',
          appliedAt: '2025-01-01T00:00:00Z',
        },
      },
    })
  })

  await page.goto('/opportunities')
  await page.getByRole('button', { name: 'Create an account' }).click()
  await page.getByLabel('Name').fill('Test User')
  await page.getByLabel('Email').fill('test@example.com')
  await page.getByLabel('Password').fill('test-password-123')
  await page.getByRole('button', { name: 'Create account', exact: true }).click()

  await page.getByRole('button', { name: 'Track (dry-run)' }).click()
  await expect(page.getByRole('status')).toContainText('No application was submitted')
  expect(signupPayload.data.name).toBe('Test User')
  expect(new URL(signupUrl).searchParams.get('redirect_to')).toContain('/opportunities')
  expect(trackingPayload).toEqual({ jobId: job.id })

  await page.getByRole('tab', { name: 'Applications' }).click()
  await expect(page.getByRole('heading', { name: 'Frontend Engineer' })).toBeVisible()
  await expect(page.getByText('Pending')).toBeVisible()
})
