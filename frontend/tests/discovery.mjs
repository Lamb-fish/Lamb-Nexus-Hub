import assert from 'node:assert/strict'
import { expect } from '@playwright/test'

async function fits(page, label) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  )
  assert.ok(overflow <= 1, label + ' overflow ' + overflow)
}

export async function checkDiscovery(alice, bob, aliceName, bobName, png) {
  bob.setDefaultTimeout(10000)
  const site = '星图实验室'
  const screenshot = { name: 'screen.png', mimeType: 'image/png', buffer: png }
  const requests = []
  bob.on('request', (req) => {
    if (new URL(req.url()).hostname === 'example.org') requests.push(req.url())
  })
  await bob.goto('/blogs')
  const author = bob.locator('.creator').filter({ hasText: aliceName })
  await author.getByRole('button', { name: '关注作者' }).click()
  await expect(author.getByRole('button', { name: '取消关注' })).toBeVisible()
  await bob.goto('/')
  await bob.getByRole('button', { name: '我的关注' }).click()
  const row = bob.locator('.article-row').filter({ hasText: '浏览器验证笔记' })
  await expect(row).toBeVisible()
  await row.getByRole('button', { name: '点赞', exact: true }).click()
  await row.getByRole('button', { name: '取消点赞' }).click()
  await row.getByRole('button', { name: '收藏', exact: true }).click()
  await expect(row.getByRole('button', { name: '取消收藏' })).toBeVisible()
  await bob.getByRole('button', { name: '我的收藏' }).click()
  await expect(bob.getByRole('heading', { name: '我的收藏' })).toBeVisible()
  await row.getByRole('button', { name: '取消收藏' }).click()
  await expect(bob.getByText('暂无符合条件的文章。')).toBeVisible()
  await bob.goto('/blogs/' + aliceName)
  await bob.getByRole('button', { name: '取消关注' }).click()
  await expect(bob.getByRole('button', { name: '关注作者' })).toBeVisible()
  await bob.goto('/?scope=following')
  await expect(bob.getByText('暂无符合条件的文章。')).toBeVisible()
  const search = bob.getByLabel('全局搜索')
  for (const keys of ['Control+k', 'Meta+k']) {
    await bob.keyboard.press(keys)
    await expect(search).toBeFocused()
    await search.blur()
  }
  await search.fill(aliceName)
  await search.press('Enter')
  await expect(bob.locator('.search-authors')).toContainText(aliceName)
  await expect(row).toBeVisible()

  await bob.setViewportSize({ width: 375, height: 812 })
  await bob.goto('/account')
  await bob.getByLabel('博客标题').fill('星图札记')
  await bob.getByLabel('个人简介').fill('<b>仅作文字显示</b>')
  await bob.getByLabel('博客主题').selectOption('Academic')
  await bob.getByLabel('主色', { exact: true }).fill('#8a325d')
  await bob.getByLabel('博客背景').setInputFiles(screenshot)
  await bob.getByRole('button', { name: '预览主题' }).click()
  await expect(bob.locator('.theme-preview .academic-layout')).toBeVisible()
  await fits(bob, 'theme preview 375')
  const profile = async (name) => (await alice.request.get('/api/blogs/' + name + '/')).json()
  assert.equal((await profile(bobName)).theme, 'Classic')
  await bob.getByRole('button', { name: '保存设置' }).click()
  await expect(bob.getByRole('status').filter({ hasText: '已保存' })).toBeVisible()
  const saved = await profile(bobName)
  assert.equal(saved.theme, 'Academic')
  assert.equal(saved.accent, '#8a325d')
  assert.ok(saved.background_url)
  assert.equal((await profile(aliceName)).theme, 'Garden')
  await bob.goto('/blogs/' + bobName)
  await expect(bob.getByRole('heading', { name: '星图札记' })).toBeVisible()
  await expect(bob.locator('.identity-copy p')).toHaveText('<b>仅作文字显示</b>')
  await expect(bob.locator('.identity-copy p b')).toHaveCount(0)
  await expect(bob.locator('.identity .cover-photo')).toHaveAttribute('src', saved.background_url)
  await expect(bob.locator('.owner-recommendation')).toHaveAttribute(
    'href',
    'https://lamb-fish.github.io/',
  )
  await bob.goto('/account')
  await bob.getByRole('button', { name: '恢复默认外观' }).click()
  await bob.getByRole('button', { name: '保存设置' }).click()
  await expect(bob.getByRole('status').filter({ hasText: '已保存' })).toBeVisible()
  const reset = await profile(bobName)
  assert.deepEqual(
    [reset.theme, reset.accent, reset.background_url, reset.blog_title],
    ['Classic', '', '', '星图札记'],
  )
  assert.equal((await profile(aliceName)).theme, 'Garden')

  await bob.goto('/directory')
  await bob.getByRole('button', { name: '提交博客' }).click()
  await bob.getByLabel('博客名称').fill(site)
  await bob.getByLabel('博客分类').fill('手记')
  await bob.getByLabel('博客网址').fill('https://example.org/stars')
  await bob.getByLabel('博客简介').fill('天文学习笔记')
  await bob.getByLabel('网站截图').setInputFiles(screenshot)
  await fits(bob, 'directory submit 375')
  await bob.getByRole('button', { name: '提交审核' }).click()
  await expect(bob.getByRole('status')).toContainText('已提交')
  await search.fill(site)
  await search.press('Enter')
  await expect(bob.getByText('暂无符合条件的文章。')).toBeVisible()
  await expect(bob.locator('.stream a').filter({ hasText: site })).toHaveCount(0)
  assert.deepEqual(requests, [])
  console.log(
    'PASS follow, saved feed, toggles, Ctrl/Cmd+K, independent themes, reset and mobile screenshot submission',
  )
}

export async function reviewSubmission(page) {
  await page.setViewportSize({ width: 1280, height: 850 })
  const row = page.locator('.el-table__row').filter({ hasText: '星图实验室' })
  await expect(row).toContainText('待审核')
  await row.getByRole('button', { name: '通过', exact: true }).click()
  await row.getByRole('button', { name: '设为精选' }).click()
  await expect(row.getByRole('button', { name: '取消精选' })).toBeVisible()
  await row.getByRole('button', { name: '站长推荐', exact: true }).click()
  await expect(row.getByRole('button', { name: '取消站长推荐' })).toBeVisible()
  await page.goto('/directory')
  await page.getByRole('button', { name: '精选推荐' }).click()
  const card = page.locator('.site-card').filter({ hasText: '星图实验室' })
  await expect(card).toHaveAttribute('href', 'https://example.org/stars')
  await expect
    .poll(() => card.locator('img').evaluate((img) => img.naturalWidth))
    .toBeGreaterThan(0)
  await page.getByRole('button', { name: '站长推荐', exact: true }).click()
  await expect(card).toContainText('站长推荐')
  await page.getByLabel('全局搜索').fill('星图实验室')
  await page.getByLabel('全局搜索').press('Enter')
  await expect(page.locator('.stream').getByRole('link', { name: /星图实验室/ })).toBeVisible()
  console.log('PASS staff review, featured screenshot, public search')
}
