export async function importMarkdown(file: File) {
  if (!/\.(md|markdown)$/i.test(file.name) || file.size > 400_000)
    throw Error('请选择不超过 400 KB 的 .md 或 .markdown 文件')
  let body: string
  try {
    body = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer())
  } catch {
    throw Error('Markdown 文件需要使用 UTF-8 编码')
  }
  if ([...body].length > 100_000 || body.includes('\u0000'))
    throw Error('正文最多 100000 个字符，且不能包含空字符')
  return body
}

export function exportMarkdown(title: string, body: string) {
  const url = URL.createObjectURL(new Blob([body], { type: 'text/markdown;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = (title.replace(/[<>:"/\\|?*\u0000-\u001f]/g, '_').trim() || '文章') + '.md'
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
