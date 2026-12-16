// Offline renderer. Raw Markdown HTML and input scripts never reach the browser.
import {createRequire} from 'node:module'
import {readFileSync, existsSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {pathToFileURL} from 'node:url'
import path from 'node:path'
const dir = process.argv[2]
const require = createRequire(path.join(dir,'package.json'))
const {Marked} = await import(pathToFileURL(require.resolve('marked')))
const src=JSON.parse(readFileSync(0,'utf8'))
const escape = s => s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const jobs=[]
function image(kind, value, inline=false) {
  if(value.length>40000 || jobs.length>=100) throw new Error('図表のサイズ・件数が上限を超えています')
  const key=createHash('sha256').update(kind+inline+value).digest('hex')
  jobs.push({kind,value,key,inline})
  return '<img src="/assets/'+key+'.png" alt="'+escape(kind==='math'?value:kind+' diagram')+'">'
}
const md=new Marked({gfm:true, renderer:{
  html(t){return escape(t.text)},
  code(t){
    if(['mermaid','chart','math'].includes(t.lang)) return '<figure>'+image(t.lang,t.text)+'</figure>\n'
    return '<pre><code>'+escape(t.text)+'</code></pre>\n'
  }
}, extensions:[
 {name:'displayMath',level:'block',start:s=>s.indexOf('$$'),
  tokenizer(s){let m=/^\$\$[ \t]*\n?([\s\S]+?)\$\$[ \t]*(?:\n|$)/.exec(s);if(m)return {type:'displayMath',raw:m[0],text:m[1]}},
  renderer(t){return '<figure>'+image('math',t.text)+'</figure>\n'}},
 {name:'inlineMath',level:'inline',start:s=>s.indexOf('$'),
  tokenizer(s){let m=/^\$(?![\s$])([^\n$]*?\S)\$(?!\d)/.exec(s);if(m)return {type:'inlineMath',raw:m[0],text:m[1]}},
  renderer(t){return image('math',t.text,true)}}
]})
let html=md.parse(src.markdown)
const files={}
if(jobs.length){
 const {chromium}=require('playwright-core')
 const executablePath=[process.env.JINN_CHROMIUM,'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe','C:/Program Files/Google/Chrome/Application/chrome.exe'].find(f=>f&&existsSync(f))
 const browser=await chromium.launch({executablePath,headless:true,chromiumSandbox:true})
 try{
  const ctx=await browser.newContext({viewport:{width:1200,height:900},deviceScaleFactor:2,offline:true,serviceWorkers:'block'})
  await ctx.route('**/*',r=>r.abort())
  const page=await ctx.newPage()
  page.setDefaultTimeout(12000)
  await page.setContent('<!doctype html><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'; font-src data:; img-src data:"><style>body{margin:0;font:16px sans-serif}main{display:inline-block;background:white;padding:4px}main svg{max-width:1080px!important;height:auto}</style><main></main>')
  const asset=name=>path.join(dir,'node_modules',name)
  for(const [name,f] of Object.entries({chart:'chart.js/dist/chart.umd.min.js',math:'katex/dist/katex.min.js',mermaid:'mermaid/dist/mermaid.min.js'})){
    if(jobs.some(j=>j.kind===name)) await page.addScriptTag({path:asset(f)})
  }
  if(jobs.some(j=>j.kind==='math')){
    const css=readFileSync(asset('katex/dist/katex.min.css'),'utf8').replace(/url\(fonts\/([^)]*)\)/g,(_,f)=>'url(data:font/woff2;base64,'+readFileSync(asset('katex/dist/fonts/'+f)).toString('base64')+')')
    await page.addStyleTag({content:css})
  }
  for (const j of jobs){
    if(files[j.key+'.png']) continue
    await page.evaluate(async ({kind,value,inline})=>{
      const el=document.querySelector('main')
      el.replaceChildren()
      if(kind==='math') katex.render(value,el,{displayMode:!inline,throwOnError:true,trust:false,maxExpand:500,maxSize:30})
      if(kind==='mermaid'){
        if(/%%\s*\{|^\s*---|^\s*click\s/im.test(value))throw new Error('外部操作や設定を含むMermaidは使えません')
        mermaid.initialize({startOnLoad:false,securityLevel:'strict',htmlLabels:false,theme:'neutral'})
        el.innerHTML=(await mermaid.render('graphArchive',value)).svg
        const svg=el.querySelector('svg')
        svg.setAttribute('width',Math.min(1080,Math.ceil(svg.viewBox.baseVal.width)))
      }
      if(kind==='chart'){
        const c=JSON.parse(value)
        if(!['bar','line','pie','doughnut','radar','scatter'].includes(c.type)||!Array.isArray(c.data?.datasets))throw new Error('Chart.js の type と data.datasets が必要です')
        const cv=document.createElement('canvas')
        cv.width=760;cv.height=400;el.append(cv)
        new Chart(cv,{type:c.type,data:c.data,options:{animation:false,responsive:false,devicePixelRatio:2}})
      }
      await document.fonts.ready
      if(el.scrollHeight>7000||el.scrollWidth>3000)throw new Error('図表が大きすぎます')
    },j)
    const png=await page.locator('main').screenshot({animations:'disabled'})
    files[j.key+'.png']=png.toString('base64')
    if(j.inline)html=html.replaceAll('src="/assets/'+j.key+'.png"', 'src="/assets/'+j.key+'.png" width="'+Math.round(png.readUInt32BE(16)/2)+'"')
  }
 }finally{await browser.close()}
}
process.stdout.write(JSON.stringify({html,files}))
