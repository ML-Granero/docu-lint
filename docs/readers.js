import {unzipSync} from './lib/fflate.js'

const limit = 20 * 1024 ** 2
const fail = message => { throw new Error(message) }
function decode(bytes) {
  const encoding = bytes[0]===255 && bytes[1]===254 ? 'utf-16le'
    : bytes[0]===254 && bytes[1]===255 ? 'utf-16be' : 'utf-8'
  let text
  try { text = new TextDecoder(encoding,{fatal:true}).decode(bytes) }
  catch { fail('Save the file as UTF-8 text or paste its contents instead.') }
  if (text.includes('\0')) fail('This looks like a binary file. Try copying the text instead.')
  return text
}
function office(bytes, word) {
  const name = word ? 'word/document.xml' : 'content.xml'
  const files = unzipSync(bytes,{filter:entry=>{
    if(entry.name!==name) return false
    if (entry.originalSize>limit) fail('The document expands beyond 20 MB. Try a smaller section.')
    return true
  }})
  if(!files[name]) fail('Cannot read this document. Export an unencrypted DOCX or ODT file.')
  const xml = decode(files[name])
  if (/<!DOCTYPE/i.test(xml)) fail('Unsupported document XML.')
  const doc = new DOMParser().parseFromString(xml,'application/xml')
  if(doc.querySelector('parsererror')) fail('This document contains unreadable XML.')
  const paragraphs = [...doc.getElementsByTagNameNS('*','p')]
  if (!word) paragraphs.push(...doc.getElementsByTagNameNS('*','h'))
  if (!word) paragraphs.sort((a,b)=>a.compareDocumentPosition(b)&4 ? -1:1)
  return paragraphs.map(p=>{
    let level, text
    if(word){
      const style=p.getElementsByTagNameNS('*','pStyle')[0]?.getAttribute('w:val')||''
      level=style.match(/^Heading([1-6])$/i)?.[1]
      text=[...p.getElementsByTagNameNS('*','t')].map(t=>t.textContent).join('')
    } else {
      if(p.localName==='h') level=p.getAttribute('text:outline-level')||1
      text=p.textContent
    }
    return (level>=1 && level<=6 ? `${'#'.repeat(level)} ` : '')+text
  }).join('\n\n')
}
function html(text){
  // Template contents stay inert, including scripts, images and external styles.
  const template = document.createElement('template')
  template.innerHTML=text
  const root=template.content
  root.querySelectorAll('script,style,iframe,noscript,template,svg,title,object').forEach(n=>{n.remove()})
  for(const el of root.querySelectorAll('h1,h2,h3,h4,h5,h6,p,li,section,div,br,tr,pre,article')){
    el.before(`\n${el.tagName.startsWith('H')?`${'#'.repeat(+el.tagName[1])} `:''}`)
    el.after('\n')
  }
  for(const el of root.querySelectorAll('a[href]')) el.replaceWith(`[${el.textContent}](link)`)
  for(const el of root.querySelectorAll('img')) el.replaceWith(`![${el.getAttribute('alt')||''}](image)`)
  return root.textContent.replace(/\n\s*\n/g,'\n\n').trim()
}
async function pdf(bytes){
  const lib=await import('./lib/pdf.min.mjs')
  lib.GlobalWorkerOptions.workerSrc=new URL('./lib/pdf.worker.min.mjs',import.meta.url).href
  const task=lib.getDocument({data:bytes,isEvalSupported:false,disableFontFace:true})
  try {
    const doc=await task.promise
    const pages=[]
    let empty=0
    for(let i=1;i<=doc.numPages;i++){
      const page=await doc.getPage(i)
      const {items}=await page.getTextContent()
      const text=items.map(t=>(t.str||'')+(t.hasEOL?'\n':' ')).join('').trim()
      if(!text) empty++
      pages.push(text)
      page.cleanup()
    }
    if(empty===pages.length) fail('No selectable text found. Scans and images are unsupported.')
    return {text:pages.join('\n\n'),note:`PDF text only. Check the reading order.${empty?' Pages without text were skipped.':''}`}
  } finally {await task.destroy()}
}
export async function readFile(file){
  if(file.size>limit) fail('Choose a file smaller than 20 MB.')
  const bytes=new Uint8Array(await file.arrayBuffer())
  const ext=file.name.toLowerCase().split('.').pop()
  let result
  if(ext==='pdf') result=await pdf(bytes)
  else if(['docx','odt'].includes(ext)){
    result={text:office(bytes,ext==='docx'),note:'Imported paragraphs and standard headings. Links and images are skipped.'}
  } else if(['htm','html'].includes(ext)) result={text:html(decode(bytes)),note:'Extracted HTML text with Markdown headings and link labels.'}
  else if(['doc','rtf','pages'].includes(ext)) fail('Export as DOCX or plain text first.')
  else result={text:decode(bytes),note:''}
  if(!result.text.trim()) fail('No readable text found. Choose another file or paste a passage.')
  return {...result,ext}
}
