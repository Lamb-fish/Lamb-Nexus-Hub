import { execFileSync } from 'node:child_process'
import assert from 'node:assert/strict'
import { review } from './review.mjs'
import { checkConsole } from './console.mjs'
import { reviewSubmission } from './discovery.mjs'
import { checkIsolation } from './account-isolation.mjs'
import { randomUUID } from 'node:crypto'
import { chromium, expect } from '@playwright/test'

const baseURL = process.env.HUB_TEST_ORIGIN
if (!baseURL || !process.env.HUB_TEST_STAFF_PASSWORD)
  throw Error('Run through manage.py test community.browser_checks')
const browser = await chromium.launch({
  channel:
    process.env.HUB_BROWSER_CHANNEL || (process.platform === 'win32' ? 'msedge' : 'chromium'),
})
console.log(process.env.HUB_BROWSER_CHANNEL || 'default', browser.version())
const page = await browser.newPage({
  baseURL,
  viewport: { width: 1440, height: 960 },
  reducedMotion: 'reduce',
})
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
page.setDefaultTimeout(10000)
async function visit(path, title) {
  await page.goto(path)
  await expect(page.getByRole('heading', { name: title, exact: true }).first()).toBeVisible()
}
async function fits(message) {
  const width = await page.evaluate(() => ({
    screen: document.documentElement.clientWidth,
    content: document.documentElement.scrollWidth,
  }))
  assert.ok(width.content <= width.screen + 1, message + ' ' + JSON.stringify(width))
}
try {
  const response = await page.request.get('/api/articles/?q=' + encodeURIComponent('一条请求'))
  const { items } = await response.json()
  await page.goto('/articles/' + items[0].id)
  await expect(page.locator('.md-editor-preview .md-editor-mermaid svg').first()).toBeVisible()
  console.log('PASS cold-load Mermaid article')
  for (const width of [360, 390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 })
    for (const [path, title] of [
      ['/', '社区动态'],
      ['/explore', '文章探索'],
      ['/blogs', '博客广场'],
      ['/directory', '独立博客导航'],
      ['/auth', '登录社区'],
      ['/missing', '页面不存在'],
    ]) {
      await visit(path, title)
      await fits(path + ' @' + width)
    }
    await page.goto('/')
    await expect(page.locator('.article-row')).toHaveCount(7)
    if (width < 1001) {
      await page.getByRole('button', { name: '导航菜单' }).click()
      await page.locator('.mobile-nav').getByRole('link', { name: '博客广场' }).click()
      await expect(page.getByRole('heading', { name: '博客广场' })).toBeVisible()
    }
  }
  console.log('PASS public routes and horizontal overflow at 360/390/768/1024/1440px')
  await visit('/explore', '文章探索')
  await page.getByRole('button', { name: '安全研究', exact: true }).click()
  await expect(page.locator('.article-row')).toHaveCount(2)
  await page.getByLabel('搜索文章').fill('动态码')
  await page.getByRole('button', { name: '搜索', exact: true }).click()
  await expect(page.locator('.article-row')).toHaveCount(1)
  await page.goto('/directory')
  await expect(page.locator('.site-card').first()).toHaveAttribute(
    'href',
    'https://lamb-fish.github.io/',
  )
  await page.goto('/blogs')
  await expect(page.locator('.author-card')).toHaveCount(4)
  for (const theme of ['Classic', 'Garden', 'Academic', 'Cyber']) {
    await page
      .locator('.author-card')
      .filter({ has: page.locator('[data-theme="' + theme + '"]') })
      .click()
    await expect(page.locator('.personal-blog .blog-cover')).toHaveAttribute('data-theme', theme)
    await expect(
      page.locator('.' + theme.toLowerCase() + '-layout .article-row').first(),
    ).toBeVisible()
    await fits(theme + ' desktop')
    for (const width of [360, 390, 768]) {
      await page.setViewportSize({ width, height: 844 })
      await fits(theme + ' @' + width)
    }
    await page.setViewportSize({ width: 1440, height: 900 })
    await page.goto('/blogs')
  }
  await page.getByRole('button', { name: '切换深浅色' }).click()
  await page.reload()
  await expect(page.locator('html')).toHaveAttribute('data-mode', 'dark')
  console.log(
    'PASS discovery filters, external destination, four blog themes and persistent dark mode',
  )

  await visit('/studio', '登录社区')
  await page.getByRole('button', { name: '创建新账号' }).click()
  const name = 'reader' + randomUUID().slice(0, 8)
  const password = randomUUID() + 'Aa9!'
  await page.getByLabel('用户名').fill(name)
  await page.getByLabel('密码', { exact: true }).fill(password)
  await page.getByRole('button', { name: '注册并登录' }).click()
  await expect(page).toHaveURL(baseURL + '/blogs/' + name)
  await page.getByRole('link', { name: '创作中心 ↗' }).click()
  await expect(page.getByRole('heading', { name: '创作中心' })).toBeVisible()
  await page.locator('main').getByRole('link', { name: '写文章', exact: true }).click()
  await page.getByRole('textbox', { name: '标题', exact: true }).fill('浏览器验证笔记')
  await page.getByLabel('可见性').selectOption('public')
  await page
    .locator('.cm-content')
    .fill('## 验证段落\n\n数学 $a+b$\n\n```mermaid\nflowchart LR\n A-->B\n```')
  await page.getByRole('button', { name: '发布文章' }).click()
  await expect(page.locator('h1')).toHaveText('浏览器验证笔记')
  await expect(page.locator('.signature')).toContainText('签名验证通过')
  await expect(page.locator('.md-editor-preview .katex').first()).toBeVisible()
  await expect(page.locator('.md-editor-preview .md-editor-mermaid svg').first()).toBeVisible()
  const toc = page.locator('.toc a').first()
  await expect(page.locator(await toc.getAttribute('href'))).toHaveText('验证段落')
  await toc.click()
  assert.ok(page.url().endsWith(await toc.getAttribute('href')))
  await page.getByRole('button', { name: '点赞 0' }).click()
  await expect(page.getByRole('button', { name: '已点赞 1' })).toBeVisible()
  await page.getByRole('button', { name: '收藏', exact: true }).click()
  await page.getByLabel('参与讨论').fill('浏览器端评论')
  await page.getByRole('button', { name: '发表评论' }).click()
  await expect(page.locator('.comment')).toContainText('浏览器端评论')
  await page.getByRole('button', { name: '举报文章' }).click()
  await page
    .getByRole('dialog', { name: '举报文章' })
    .getByLabel('举报原因')
    .fill('检查社区文章内容')
  await page.getByRole('button', { name: '提交举报' }).click()
  await expect(page.getByRole('button', { name: '举报文章' })).toBeDisabled()
  const article = page.url()
  await page.setViewportSize({ width: 390, height: 844 })
  for (const [path, title] of [
    [article, '浏览器验证笔记'],
    ['/studio', '创作中心'],
    ['/write', '写文章'],
    ['/account', '账户设置'],
    ['/blogs/' + name, name],
  ]) {
    await visit(path, title)
    await fits(path + ' @390')
  }
  await visit('/account', '账户设置')
  await page.getByLabel('个人简介').fill('本地测试简介')
  await page.getByLabel('博客主题').selectOption('Garden')
  await page.getByRole('button', { name: '保存设置' }).click()
  await expect(page.getByRole('status')).toContainText('已保存')
  await visit('/blogs/' + name, name)
  await expect(page.locator('.personal-blog .blog-cover')).toHaveAttribute('data-theme', 'Garden')
  await page.goto('/private')
  await page.getByLabel('私密标题').fill('只属于作者的笔记')
  await page.getByLabel('摘要', { exact: true }).fill('加密摘要')
  await page.getByLabel('正文', { exact: true }).fill('第一版正文')
  await page.getByRole('button', { name: '保存为新版本' }).click()
  await expect(page.getByText('版本 1 / 1')).toBeVisible()
  await page.getByLabel('正文', { exact: true }).fill('第二版正文')
  await page.getByRole('button', { name: '保存为新版本' }).click()
  await expect(page.getByText('版本 2 / 2')).toBeVisible()
  await page.getByRole('button', { name: '上一版本' }).click()
  await expect(page.getByLabel('正文', { exact: true })).toHaveValue('第一版正文')
  await page.goto('/security')
  await expect(page.getByRole('heading', { name: '账号安全中心' })).toBeVisible()
  await expect(page.getByText(/登录成功/).first()).toBeVisible()
  await page.goto('/blogs/' + name)
  if (process.env.HUB_REVIEW) await review(page, name, article)
  await checkIsolation(browser, page, baseURL, name)
  await page.goto('/docs/')
  await expect(page.locator('.swagger-ui .info .title')).toContainText('Lamb Nexus Hub API')
  await visit('/account', '账户设置')
  await page.getByRole('button', { name: '退出登录' }).click()
  await expect(page).toHaveURL(baseURL + '/')
  await visit('/auth', '登录社区')
  if (process.env.HUB_REVIEW) {
    await page.setViewportSize({ width: 1440, height: 960 })
    await page.getByRole('button', { name: '切换深浅色' }).click()
    await page.screenshot({ path: '../docs/validation/screens/login-1440.png' })
    await page.getByRole('button', { name: '切换深浅色' }).click()
    await page.setViewportSize({ width: 390, height: 844 })
    await page.screenshot({ path: '../docs/validation/screens/login-390.png' })
  }
  await page.getByLabel('用户名').fill('previewStaff')
  await page.getByLabel('密码', { exact: true }).fill(process.env.HUB_TEST_STAFF_PASSWORD)
  await page.getByRole('button', { name: '登录', exact: true }).click()
  const enrollment = page.locator('[data-enrollment]')
  await expect(enrollment).toBeVisible()
  const token = execFileSync(
    process.env.HUB_TEST_PYTHON,
    ['-c', 'import sys,pyotp;print(pyotp.TOTP(sys.stdin.read()).now())'],
    { input: await enrollment.innerText(), encoding: 'utf8' },
  ).trim()
  await page.getByLabel('动态码或一次性恢复码').fill(token)
  await page.getByRole('button', { name: '登录', exact: true }).click()
  await page.getByRole('button', { name: '已保存，进入博客' }).click()
  await expect(page).toHaveURL(baseURL + '/blogs/previewStaff')
  await visit('/admin', '管理员工作台')
  await expect(page.getByRole('heading', { name: '安全审计' })).toBeVisible()
  await fits('admin @390')
  if (process.env.HUB_REVIEW)
    await page.screenshot({ path: '../docs/validation/screens/admin-390.png' })
  await checkConsole(page, name)
  await page.getByRole('button', { name: '站点管理', exact: true }).click()
  await expect(page.locator('.el-table')).toContainText('Lamb Fish')
  await reviewSubmission(page)
  assert.deepEqual(errors, [])
  console.log(
    'PASS registration, publishing, KaTeX, Mermaid, TOC, interactions, settings, staff login and admin',
  )
} finally {
  await browser.close()
}
