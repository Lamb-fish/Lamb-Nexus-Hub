// Render original column layouts with the supplied, unchanged brand mark.
import { chromium } from '@playwright/test'
import { readFileSync, writeFileSync } from 'node:fs'
import { h } from 'vue'
import { renderToString } from 'vue/server-renderer'
import * as icons from 'lucide-vue-next'

const dir = new URL('../../backend/community/launch/', import.meta.url)
const { columns, articles } = JSON.parse(readFileSync(new URL('manifest.json', dir)))
const logo = 'data:image/png;base64,' + readFileSync(new URL('../../图片/logo.png',import.meta.url)).toString('base64')
const symbols = ['Orbit','KeyRound','ShieldCheck','BrainCircuit','CodeXml','Telescope']
const drawings = [
  'Orbit', 'Network', 'FilePenLine', 'Map',
  'KeyRound', 'Signature', 'Grid3X3', 'Fingerprint',
  'ScanSearch', 'ListChecks', 'CarFront', 'SatelliteDish',
  'Bot', 'Workflow', 'Cpu', 'Vault',
  'Layers', 'Container', 'GitPullRequest', 'Timer',
  'LockKeyhole', 'Atom', 'Binary', 'Satellite'
]
const notes = [
  'λ   ·   NEXUS', 'Δ   /   shared', '#  /  MD', 'v1 → v2',
  'RSA   ·   ECC', 'r, s   /   ECDSA', 'As + e', 'ZK   /   π',
  'AI   /   REVIEW', '✓   /   ACL', 'CAN   /   HSM', '↗   /   SPACE',
  'LLM  →  ACT', 'f ( x )', 'FLOP / B', 'DATA   ·   φ',
  'Vue   /   API', 'OCI   /   VOL', 'git   /   main', 'Δt   /   30 s',
  'ML-KEM', 'α|0〉+ β|1〉', 'Σ   /   AI', 'LEO   /   NTN'
]
function icon(name,size,strokeWidth){
  if (!icons[name]) throw new Error(name)
  return renderToString(h(icons[name],{size,strokeWidth}))
}
const browser = await chromium.launch({channel:process.env.HUB_BROWSER_CHANNEL || 'msedge'})
try {
  const page = await browser.newPage({viewport:{width:1200,height:900}})
  const sheet=[]
  for (const [c,col] of columns.entries()){
    const cards=[]
    for(const i of [-1,0,1,2,3]){
      const av=i===-1, n=c*4+i, a=articles[n], key=av?col.username:a.slug
      const width=av?512:1024, height=av?512:720
      const angle=av?25:[-23,19,-36,32][i]
      const stars=Array.from({length:66},(_,k)=>{
        const x=(k*179+31*n+500)%width, y=(k*k*11+37*c+21)%height
        return k%9===2? `<path transform="translate(${x} ${y}) scale(${av?0.65:1})" d="M0 -18 Q2 -2 14 0 Q2 2 0 18 Q-2 2 -14 0 Q-2 -2 0 -18" fill="#fbeae0"/>`:
          `<circle cx="${x}" cy="${y}" r="${k%3+1}" fill="white" opacity=".55"/>`
      }).join('')
      await page.setContent(`<style>
        body{margin:0;color:#fff7ed;font:600 29px 'Segoe UI','Microsoft YaHei'}
        main{width:${width}px;height:${height}px;position:relative;overflow:hidden;
          background:${av?'':'linear-gradient(transparent 52%,#18223888),'}radial-gradient(ellipse at ${30+i*18}% 110%,#f4d2c4 2%,#cabed5aa 23%,transparent 58%),
          linear-gradient(${142+i*9}deg,#182238 1%,${col.accent} 49%,#97a1d5)}
        .sky{position:absolute;inset:0;background-image:radial-gradient(#fff3 1.25px,transparent 1.25px);background-size:26px 26px}
        img,b,header,footer,section{position:absolute;display:flex;align-items:center;justify-content:center}
        b{background:${col.accent};border:8px solid;border-radius:50%;width:134px;height:134px;left:316px;top:310px;box-shadow:0 8px 25px #18223866}
        img{width:420px;height:420px;left:46px;top:40px;object-fit:contain;filter:drop-shadow(0 12px 14px #18223855)}
        header{top:52px;left:77px;right:77px;gap:17px;letter-spacing:2px}header span{margin-left:auto;font:24px Consolas;letter-spacing:4px}
        section{inset:120px 0 190px;filter:drop-shadow(0 6px 12px #18223866)}
        footer{bottom:77px;width:100%;font-size:${!av&&a.label.length>12?54:66}px;letter-spacing:2px;text-shadow:0 4px 17px #18223888}
        small{position:absolute;width:100%;bottom:34px;text-align:center;font:600 24px Consolas;letter-spacing:5px}
        .first img{width:360px;height:360px;left:332px;top:139px}
      </style><main>
        <svg class="sky" width="${width}" height="${height}">${stars}
        <g transform="translate(${width/2} ${av?255:321}) rotate(${angle})" fill="none" stroke="#fbeae0">
          <ellipse rx="${width*.435}" ry="${height*.17}" stroke-width="3" opacity=".8"/>
          <ellipse rx="${width*.47}" ry="${height*.22}" stroke-dasharray="3 12" stroke-width="2"/>
          <circle r="${height*.27}" fill="#ffffff0e" stroke-opacity=".5" />
          <circle r="${height*.30}" stroke-opacity=".4" stroke-width="6" stroke-dasharray="2 13" />
          <circle cx="${width*.435}" r="13" fill="#f4d2c4"/><circle cx="${-width*.435}" r="9" fill="#fbeae0"/>
        </g></svg>
        ${av?`<img src="${logo}"><b>${await icon(symbols[c],86,2.2)}</b>`:
         `<header>${await icon(symbols[c],38,2)} ${col.name}<span>0${i+1} / 04</span></header>
          ${n===0?`<div class="first"><img src="${logo}"></div>`:`<section>${await icon(drawings[n],268,1.25)}</section>`}
          <footer>${a.label}</footer><small>${notes[n]}</small>`}
      </main>`)
      await page.evaluate(()=>Promise.all([...document.images].map(img=>img.decode())))
      const data=await page.locator('main').screenshot({type:'jpeg',quality:90})
      writeFileSync(new URL(key+'.jpg',dir),data)
      cards.push(`<img style="height:140px;border-radius:${av?'50%':'8px'}" src="data:image/jpeg;base64,${data.toString('base64')}">`)
    }
    sheet.push('<div style="display:flex;gap:12px;margin:12px">'+cards.join('')+'</div>')
  }
  await page.setContent('<style>body{background:#f6f5f9;margin:0;width:1010px}</style>'+sheet.join(''))
  await page.locator('body').screenshot({path:'../.runtime/launch/columns.jpg',type:'jpeg',quality:94})
} finally {
  await browser.close()
}
