import { chromium, firefox, webkit, expect } from '@playwright/test'
import { mkdirSync, writeFileSync } from 'node:fs'
const recheck = process.env.HUB_RECHECK === '1'
const channel = process.env.HUB_BROWSER_CHANNEL || 'msedge'
const dir = '../docs/validation' + (recheck ? '/recheck' : '')
mkdirSync(dir + '/screens', { recursive: true })
const baseURL = 'http://127.0.0.1:8088/'
const engine = { webkit, firefox }[channel] || chromium
// Isolate the loopback-only browser from proxy settings inherited from the host.
const env = { ...process.env, NO_PROXY: '127.0.0.1,localhost', no_proxy: '127.0.0.1,localhost' }
const browser = await engine.launch({
  env,
  ...(engine === chromium ? { channel } : {}),
  ...(engine === firefox ? { firefoxUserPrefs: { 'network.proxy.type': 0 } } : {}),
})
const prefix = recheck ? channel + '-' : ''
console.log(channel, browser.version())
const routes = []
const errors = []
try {
  for (const width of [1440, 390]) {
    const page = await browser.newPage({ baseURL, viewport: {width, height: width === 390 ? 844 : 960} })
    page.setDefaultTimeout(10000)
    page.on('pageerror', (e) => errors.push(e.message))
    page.on('response', (res) => {
      if (res.status() >= 400) errors.push([new URL(res.url()).pathname, res.status()])
    })
    await page.route('**/*', route => route.request().url().startsWith(baseURL) ? route.continue() : route.abort())
    async function check(label, selector) {
      await page.locator(selector).first().waitFor()
      await page.waitForTimeout(label === 'community' ? 1300 : 450)
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
      routes.push({width,label,overflow})
      expect(overflow).toBeLessThanOrEqual(1)
      if (['community','post'].includes(label)) await page.screenshot({path: dir+'/screens/'+prefix+'live-'+label+'-'+width+'.png'})
    }
    const initial = await page.goto('/')
    expect(initial.status()).toBe(200)
    if (width === 390) await page.getByRole('button',{name:'切换深浅色'}).click()
    await check('community','.article-row')
    await page.locator('.article-row a[href^="/articles/"]').first().click()
    await check('post','.reading .md-editor-preview')
    await page.evaluate(() => window.scrollTo(0,document.body.scrollHeight))
    await expect(page.getByRole('progressbar')).toHaveAttribute('aria-valuenow','100')
    for(const [path, selector] of [['explore','.article-row'],['blogs','.author-card'],['directory','.site-card']]) {
      if (width===390) await page.getByRole('button',{name:'导航菜单'}).click()
      await page.locator((width===390?'.mobile-nav':'.topnav')+' a[href="/'+path+'"]').click()
      await check(path,selector)
    }
    await page.locator('.foot a[href="/docs/"]').click()
    await check('docs','.swagger-ui .info')
    await page.goto('/studio')
    await check('auth','input[type=password]')
    await expect(page).toHaveURL(baseURL+'auth')
    await page.close()
  }
  expect(errors).toEqual([])
  writeFileSync(dir+'/'+prefix+'live.json',JSON.stringify({channel,version:browser.version(),routes,errors},null,2))
  console.log(routes)
} finally { await browser.close() }
