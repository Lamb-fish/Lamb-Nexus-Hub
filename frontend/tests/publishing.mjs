import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { expect } from '@playwright/test'

export async function checkPublishing(alice, bob, origin, png) {
  const title = '发布与撤回的版本笔记'
  const code = 'const total = 2;'
  const source = [
    '## 发布记录',
    '',
    '```javascript',
    code,
    '```',
    '',
    '公式 $a+b$。',
    '',
    '<iframe title="标记示例"></iframe>',
    '',
    '```mermaid',
    'flowchart LR',
    ' A-->B',
    '```',
    '',
  ].join('\n')
  await alice.setViewportSize({ width: 1280, height: 800 })
  await alice.goto('/write')
  await alice.getByLabel('导入 Markdown').setInputFiles({
    name: title + '.md',
    mimeType: 'text/markdown',
    buffer: Buffer.from(source),
  })
  await expect(alice.getByRole('textbox', { name:'标题', exact:true })).toHaveValue(title)
  const downloaded = alice.waitForEvent('download')
  await alice.getByRole('button', { name: '导出 Markdown' }).click()
  assert.equal(await readFile(await (await downloaded).path(), 'utf8'), source)
  await alice.getByRole('combobox', { name: /^分类/ }).fill('发布测试')
  await alice.getByLabel('标签', { exact: true }).fill('版本，联调')
  const file = { name: 'diagram.png', mimeType: 'image/png', buffer: png }
  await alice.getByLabel('文章封面').setInputFiles(file)
  const cover = alice.getByAltText('封面预览')
  await expect(cover).toBeVisible()
  const imgUrl = await cover.getAttribute('src')
  await alice.locator('.cm-content').press('Control+End')
  await alice.locator('.md-editor input[type=file][multiple]').setInputFiles(file)
  const preview = alice.locator('.md-editor-preview')
  await expect(preview.locator('img[src="' + imgUrl + '"]')).toBeVisible()
  await expect(preview.locator('.hljs-keyword').first()).toHaveText('const')
  await expect(preview.locator('iframe')).toHaveCount(0)
  await alice.getByRole('button', { name: '保存文章' }).click()
  await expect(alice.locator('h1')).toHaveText(title)
  const path = new URL(alice.url()).pathname
  const data = '/api' + path + '/'
  assert.equal((await bob.request.get(data)).status(), 404)
  assert.equal((await bob.request.get(imgUrl)).status(), 404)
  await alice.getByRole('link', { name: '编辑', exact: true }).click()
  await alice.getByLabel('可见性').selectOption('public')
  await alice.getByRole('button', { name: '发布文章' }).click()
  await expect(alice.locator('h1')).toHaveText(title)
  await bob.goto('/')
  await expect(bob.locator('.rightrail').getByRole('link', { name: /站长博客/ })).toHaveAttribute(
    'href',
    'https://lamb-fish.github.io/',
  )
  const card = bob.locator('.article-row').filter({ hasText: title })
  await expect(card.locator('.post-thumb')).toHaveAttribute('src', imgUrl)
  await card.locator('.rowtitle').click()
  await expect(bob.locator('.signature')).toContainText('签名验证通过')
  const rendered = bob.locator('.md-editor-preview')
  await expect(rendered.locator('iframe')).toHaveCount(0)
  await expect(rendered).toContainText('<iframe')
  await expect(rendered.locator('.hljs-keyword').first()).toHaveText('const')
  await expect(rendered.locator('.md-editor-mermaid svg.flowchart')).toBeVisible()
  await expect(rendered.locator('.katex').first()).toBeVisible()
  await expect(rendered.locator('img[src="' + imgUrl + '"]')).toBeVisible()
  await bob.context().grantPermissions(['clipboard-read', 'clipboard-write'], { origin })
  await rendered.locator('.md-editor-code').first().hover()
  await rendered.locator('.md-editor-copy-button').first().click()
  await expect
    .poll(async () => (await bob.evaluate(() => navigator.clipboard.readText())).trim())
    .toBe(code)
  await bob.getByLabel('参与讨论').fill('读者跨账号提问')
  await bob.getByRole('button', { name: '发表评论' }).click()
  await expect(bob.locator('.comment')).toContainText('读者跨账号提问')
  await expect(bob.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '100')
  await alice.reload()
  await alice.locator('.comment').getByRole('button', { name: '回复', exact: true }).click()
  await alice.getByLabel('参与讨论').fill('作者的定向回复')
  await alice.getByRole('button', { name: '发表回复' }).click()
  await expect(alice.locator('.comment').first()).toContainText('作者的定向回复')
  await bob.reload()
  await expect(bob.locator('.comment').first().locator('.reply-to')).toBeVisible()
  assert.equal((await bob.request.get(data + 'versions/')).status(), 404)
  alice.once('dialog', (dialog) => dialog.accept())
  await alice.getByRole('button', { name: '撤回为草稿' }).click()
  await expect(alice.getByText('文章发布后开放评论。')).toBeVisible()
  assert.equal((await bob.request.get(data)).status(), 404)
  assert.equal((await bob.request.get(imgUrl)).status(), 404)
  await bob.goto('/')
  await expect(bob.locator('.article-row').first()).toBeVisible()
  await expect(bob.locator('.article-row').filter({ hasText: title })).toHaveCount(0)
  await alice.getByRole('link', { name: '编辑', exact: true }).click()
  await alice.getByRole('textbox', { name:'标题', exact:true }).fill(title + '修订')
  await alice.getByRole('button', { name: '保存文章' }).click()
  await expect(alice.locator('h1')).toHaveText(title + '修订')
  await alice.getByRole('link', { name: '编辑', exact: true }).click()
  await alice.getByText('版本历史 · 当前 v4').click()
  await alice.locator('.revision-row').filter({ hasText: 'v1' }).click()
  await expect(alice.locator('.revision-preview')).toContainText(code)
  alice.once('dialog', (dialog) => dialog.accept())
  await alice.getByRole('button', { name: '恢复到编辑器' }).click()
  await alice.getByRole('button', { name: '保存文章' }).click()
  await expect(alice.locator('h1')).toHaveText(title)
  assert.equal((await (await alice.request.get(data)).json()).version, 5)
  alice.once('dialog', (dialog) => dialog.accept())
  await alice.locator('.actions').getByRole('button', { name: '删除', exact: true }).click()
  await expect(alice).toHaveURL(origin + '/')
  assert.equal((await alice.request.get(data)).status(), 404)
  await alice.setViewportSize({ width: 390, height: 844 })
  console.log(
    'PASS Markdown import/export, native image upload, sanitization, highlighting/clipboard, publication, cross-user replies, withdrawal, history restoration and deletion',
  )
}
