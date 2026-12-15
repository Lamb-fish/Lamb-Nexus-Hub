import { checkDiscovery } from './discovery.mjs'
import { checkPublishing } from './publishing.mjs'
import assert from 'node:assert/strict'
import { randomUUID } from 'node:crypto'
import { expect } from '@playwright/test'

export async function checkIsolation(browser, alice, origin, aliceName) {
  // A separate context has an independent cookie jar, also shared by its APIRequestContext.
  const bob = await browser.newPage({ baseURL: origin })
  const bobName = 'reader' + randomUUID().slice(0, 8)
  const password = randomUUID() + 'Q5!'
  const session = async (page) => (await page.request.get('/api/session/')).json()
  async function write(page, method, path, data) {
    const { csrf } = await session(page)
    return page.request.fetch('/api/' + path, { method, headers: { 'X-CSRFToken': csrf }, data })
  }
  try {
    await bob.goto('/auth')
    await bob.getByRole('button', { name: '创建新账号' }).click()
    await bob.getByLabel('用户名').fill(bobName)
    await bob.getByLabel('密码', { exact: true }).fill(password)
    await bob.getByRole('button', { name: '注册并登录' }).click()
    await expect(bob).toHaveURL(origin + '/blogs/' + bobName)
    assert.equal((await session(alice)).user.name, aliceName)
    assert.equal((await session(bob)).user.name, bobName)

    await bob.goto('/account')
    await bob.getByLabel('昵称', { exact: true }).fill('星图读者')
    await bob.getByLabel('GitHub 主页').fill('https://github.com/example')
    await bob.getByLabel('独立博客地址').fill('https://example.org/notes')
    await bob.getByLabel('个人简介').fill('我的独立测试资料')
    await bob.getByRole('button', { name: '保存设置' }).click()
    await expect(bob.getByRole('status')).toContainText('已保存')
    const png = await bob.locator('.mark').screenshot()
    await bob
      .getByLabel('上传头像')
      .setInputFiles({ name: 'photo.png', mimeType: 'image/png', buffer: png })
    await expect(bob.getByRole('status')).toContainText('头像已更新')
    await bob.goto('/blogs/' + bobName)
    await expect(bob.getByRole('heading', { name: '星图读者' })).toBeVisible()
    await expect(bob.getByRole('link', { name: 'GitHub ↗' })).toHaveAttribute(
      'href',
      'https://github.com/example',
    )
    await expect(bob.getByRole('link', { name: '独立博客 ↗' })).toHaveAttribute(
      'href',
      'https://example.org/notes',
    )
    const avatar = await bob.getByAltText('作者头像').getAttribute('src')
    const picture = await alice.request.get(avatar, { headers: { Accept: 'image/jpeg' } })
    assert.equal(picture.headers()['content-type'], 'image/jpeg')
    assert.equal((await picture.body()).readUInt16BE(), 0xffd8)

    const article = {
      title: '两用户隔离检查',
      body: '仅作者可读',
      category: '测试',
      tags: [],
      visibility: 'draft',
    }
    const created = await write(alice, 'POST', 'articles/', article)
    assert.equal(created.status(), 201)
    const path = 'articles/' + (await created.json()).id + '/'
    assert.equal((await alice.request.get('/api/' + path)).status(), 200)
    assert.equal((await bob.request.get('/api/' + path)).status(), 404)
    assert.equal((await write(bob, 'PUT', path, article)).status(), 404)
    assert.equal((await write(bob, 'DELETE', path)).status(), 404)
    const aliceId = (await session(alice)).user.id
    assert.equal(
      (await write(bob, 'PATCH', 'account/', { id: aliceId, nickname: '错位写入' })).status(),
      400,
    )
    assert.equal(
      (
        await write(bob, 'PUT', 'admin/members/' + aliceId + '/role/', { role: 'moderator' })
      ).status(),
      403,
    )
    assert.equal(
      (await bob.request.patch('/api/account/', { data: { bio: '缺少令牌' } })).status(),
      403,
    )
    assert.equal((await session(alice)).user.bio, '本地测试简介')

    await bob.goto('/account')
    await bob.getByRole('button', { name: '退出登录' }).click()
    await expect(bob).toHaveURL(origin + '/')
    assert.equal((await session(bob)).user, null)
    assert.equal((await bob.request.get('/api/account/')).status(), 403)
    assert.equal((await session(alice)).user.name, aliceName)
    await bob.goto('/auth')
    await bob.getByLabel('用户名').fill(bobName)
    await bob.getByLabel('密码', { exact: true }).fill(password)
    await bob.getByRole('button', { name: '登录', exact: true }).click()
    await expect(bob).toHaveURL(origin + '/blogs/' + bobName)
    await expect(bob.getByRole('heading', { name: '星图读者' })).toBeVisible()
    await checkPublishing(alice, bob, origin, png)
    await checkDiscovery(alice, bob, aliceName, bobName, png)
    console.log(
      'PASS two real sessions: own blog on register/login, persisted avatar and links, cross-account writes and draft reads denied, independent logout',
    )
  } finally {
    await bob.close()
  }
}
