import { expect } from '@playwright/test'
import { mkdirSync, writeFileSync } from 'node:fs'

export async function review(page, name, article) {
  const dir = '../docs/validation/screens'
  mkdirSync(dir, { recursive: true })
  const checks = []
  const pages = [
    ['home', '/', '.article-row'],
    ['explore', '/explore', '.article-row'],
    ['blogs', '/blogs', '.author-card'],
    ['directory', '/directory', '.site-card'],
    ['profile', '/blogs/' + name, '.blog-cover'],
    ['reading', article, '.md-editor-preview h2'],
    ['studio', '/studio', '.studio-row'],
    ['editor', '/write', '.md-editor'],
    ['account', '/account', '.form-card'],
    ['private', '/private', 'textarea'],
    ['security', '/security', '.security-center li'],
    ['docs', '/docs/', '.swagger-ui .info'],
    ['404', '/not-found', '.error-page'],
    ['empty', '/explore?q=NoSuchTopic8763', '.empty img'],
  ]
  async function capture(id, width) {
    await page.evaluate(() =>
      Promise.all([...document.images].filter((i) => i.loading !== 'lazy').map((i) => i.decode())),
    )
    await page.waitForTimeout(160)
    const result = await page.evaluate(() => ({
      mode: document.documentElement.dataset.mode,
      viewport: document.documentElement.clientWidth,
      content: document.documentElement.scrollWidth,
      brokenImages: [...document.images].filter((i) => i.complete && !i.naturalWidth).length,
      title: document.querySelector('main h1')?.textContent.trim(),
    }))
    checks.push({ id, ...result })
    await page.screenshot({ path: dir + '/' + id + '-' + width + '.png' })
    writeFileSync('../docs/validation/visual.json', JSON.stringify(checks, null, 2))
    expect(result.content, `${id} ${width}px`).toBeLessThanOrEqual(result.viewport + 1)
    expect(result.brokenImages, `${id} ${width}px`).toBe(0)
  }
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: width === 1440 ? 960 : 844 })
    await page.evaluate(
      (mode) => localStorage.setItem('hub-mode', mode),
      width === 1440 ? 'light' : 'dark',
    )
    for (const [id, path, ready] of pages) {
      await page.goto(path)
      await page.locator(ready).first().waitFor({ timeout: 10000 })
      if (id === 'reading') {
        await page.locator('.signature summary').click()
        await page.locator('.signature button').click()
        await expect(page.locator('.signature [role=status]')).toContainText('平台验签通过')
        await page.evaluate(() => window.scrollTo(0, 0))
      }
      await capture(id, width)
    }
  }
  await page.route(
    '**/api/articles/?*',
    (route) => route.fulfill({ status: 503, json: { detail: '文章暂时无法读取' } }),
    { times: 1 },
  )
  await page.goto('/explore')
  await expect(page.getByRole('alert')).toContainText('文章暂时无法读取')
  await capture('error', 390)
  await page.getByRole('button', { name: '重新加载' }).click()
  await expect(page.locator('.article-row').first()).toBeVisible()
  console.log(
    'Review:',
    checks.length,
    'screens',
    checks.filter((r) => r.content > r.viewport + 1 || r.brokenImages),
  )
}
