import { chromium } from '@playwright/test'
import { mkdirSync, writeFileSync } from 'node:fs'
const stage = process.argv[2]
if (!['before', 'after'].includes(stage)) throw new Error('Pass before or after')
const dir = '../docs/validation'
mkdirSync(dir + '/screens', { recursive: true })
const browser = await chromium.launch({ channel: 'msedge' })
const output = []
try {
  for (const width of [1440, 390]) {
    for (let i = 0; i < 6; i++) {
      const page = await browser.newPage({ viewport: { width, height: width === 390 ? 844 : 960 } })
      await page.addInitScript(() => {
        new PerformanceObserver((list) => {
          window.heroPaint = list.getEntries().at(-1).startTime
        }).observe({ type: 'largest-contentful-paint', buffered: true })
      })
      await page.goto('http://127.0.0.1:8088/')
      await page.locator('.article-row').first().waitFor()
      await page.locator('.banner-image img').evaluate((img) => img.decode())
      await page.waitForTimeout(700)
      output.push(
        await page.evaluate(
          ({ width, i }) => {
            const entries = performance.getEntriesByType('resource')
            return {
              width,
              run: i,
              edge: navigator.userAgent,
              lcp_ms: window.heroPaint,
              fcp_ms: performance.getEntriesByName('first-contentful-paint')[0]?.startTime,
              encoded_bytes: entries.reduce((t, r) => t + r.encodedBodySize, 0),
              image_bytes: entries.find(
                (e) => e.name === document.querySelector('.banner-image img').currentSrc,
              )?.encodedBodySize,
            }
          },
          { width, i },
        ),
      )
      if (i === 0) await page.screenshot({ path: dir + '/screens/' + stage + '-' + width + '.png' })
      await page.close()
    }
  }
  writeFileSync(dir + '/' + stage + '.json', JSON.stringify(output, null, 2))
  console.log(output.map((r) => [r.width, r.lcp_ms, r.encoded_bytes, r.image_bytes]))
} finally {
  await browser.close()
}
