// Encode the supplied, uncropped brand art for browser delivery.
import { chromium } from '@playwright/test'
import { writeFileSync, mkdirSync } from 'node:fs'
const browser = await chromium.launch({ channel: process.env.HUB_BROWSER_CHANNEL || 'msedge' })
const page = await browser.newPage()
mkdirSync('src/assets', { recursive: true })
try {
  for (const [name, widths] of Object.entries({
    'hero-banner': [780, 1560, 2172],
    'mascot-login': [540],
    'mascot-empty': [290],
    'mascot-404': [480],
    favicon: [96],
  })) {
    await page.goto(new URL('../../图片/' + name + '.png', import.meta.url).href)
    for (const width of widths) {
      const data = await page.evaluate(async (w) => {
        const img = document.images[0]
        await img.decode()
        const canvas = document.createElement('canvas')
        canvas.width = w
        canvas.height = Math.round((w * img.naturalHeight) / img.naturalWidth)
        const ctx = canvas.getContext('2d')
        ctx.imageSmoothingQuality = 'high'
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height)
        return canvas.toDataURL('image/webp', 0.9).split(',')[1]
      }, width)
      const file = 'src/assets/' + name + '-' + width + '.webp'
      writeFileSync(file, Buffer.from(data, 'base64'))
      console.log(file, Buffer.from(data, 'base64').length)
    }
  }
} finally {
  await browser.close()
}
