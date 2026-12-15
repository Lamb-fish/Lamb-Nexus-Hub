import { config } from 'md-editor-v3'
import katex from 'katex'
import hljs from 'highlight.js/lib/common'
import 'highlight.js/styles/github.css'
import mermaidAsset from 'mermaid/dist/mermaid.min.js?url'
import DOMPurify from 'dompurify'
import 'katex/dist/katex.min.css'
import 'md-editor-v3/lib/style.css'

// md-editor renders a populated preview before an asynchronously inserted script finishes.
type MermaidEngine = typeof import('mermaid').default
type MermaidConfig = Parameters<MermaidEngine['initialize']>[0]
let library: Promise<MermaidEngine> | undefined
let diagramConfig: MermaidConfig = {}
function loadDiagramEngine() {
  if (!library) {
    library = new Promise<MermaidEngine>((resolve, reject) => {
      const script = document.createElement('script')
      script.src = mermaidAsset
      script.onload = () => resolve((window as Window & { mermaid: MermaidEngine }).mermaid)
      script.onerror = () => {
        library = undefined
        script.remove()
        reject(Error('图表组件加载失败'))
      }
      document.head.appendChild(script)
    })
  }
  return library
}
const diagrams = {
  initialize(options: MermaidConfig) {
    diagramConfig = options
  },
  async render(...args: Parameters<MermaidEngine['render']>) {
    const engine = await loadDiagramEngine()
    engine.initialize({
      theme: document.documentElement.dataset.mode === 'dark' ? 'dark' : 'default',
      ...diagramConfig,
      startOnLoad: false,
      securityLevel: 'strict',
      htmlLabels: false,
      flowchart: { htmlLabels: false },
      maxTextSize: 30000,
    })
    return engine.render(...args)
  },
}

config({
  markdownItConfig(md) {
    md.set({ html: false })
  },
  editorExtensions: {
    highlight: { instance: hljs },
    katex: { instance: katex },
    mermaid: { instance: diagrams, enableZoom: false },
  },
  mermaidConfig: (base) => ({
    ...base,
    securityLevel: 'strict',
    flowchart: { htmlLabels: false },
    maxTextSize: 30000,
  }),
})
export const clean = (html: string) =>
  DOMPurify.sanitize(html, {
    FORBID_TAGS: ['form', 'iframe', 'object', 'embed', 'style', 'input', 'button', 'base', 'link', 'meta'],
    FORBID_ATTR: ['srcdoc', 'formaction', 'autofocus'],
  })
export const cleanDiagram = async (svg: string) =>
  DOMPurify.sanitize(svg, {
    USE_PROFILES: { svg: true, svgFilters: true },
    FORBID_TAGS: ['foreignObject', 'a', 'image', 'style', 'animate', 'set', 'animateTransform'],
    FORBID_ATTR: ['style', 'href', 'xlink:href'],
  })
export const headingId = ({ index }: { index: number }) => 'article-heading-' + index
export const markdownProps = {
  sanitize: clean,
  sanitizeMermaid: cleanDiagram,
  mdHeadingId: headingId,
  noEcharts: true,
  noImgZoomIn: true,
}
