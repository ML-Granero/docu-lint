import {editingPrompt,setupAgent} from './agent.js'
import {documentView,findingsView} from './review.js'
import {acknowledge,analysis} from './analysis.js'
import {readFile} from './readers.js'
const $ = id => document.getElementById(id)
const input=$('text'), profile=$('profile'), run=$('run')
const disabled=new Set()
let fileName='', ext='', report, serial=0, worker, loading=false
let reportRows=[]
$('rooms').onchange=()=>{ $('brand').hidden=!$('rooms').checked }
acknowledge($('credit'))
const profiles=JSON.parse((await (await fetch('./engine.json')).json())['profiles.json'])
profile.onchange=()=>{ $('description').textContent=profiles[profile.value].description }
profile.onchange()
$('help').onclick=() => document.querySelector('dialog').showModal()
document.querySelector('.close').onclick=() => document.querySelector('dialog').close()
function tabs(paste){
  $('paste').setAttribute('aria-pressed',paste)
  $('upload').setAttribute('aria-pressed',!paste)
  $('editor').hidden=!paste
  $('drop').hidden=paste
  if(paste) input.focus()
}
$('paste').onclick=()=>tabs(true)
$('upload').onclick=()=>tabs(false)
$('browse').onclick=()=>$('file').click()
function count(){
  const n=input.value.match(/\S+/g)?.length||0
  $('words').textContent=n.toLocaleString()+(n===1?' word':' words')
}
function setText(text,name='',type='',note=''){
  fileName=name
  ext=type
  input.value=text
  $('note').textContent=[name,note].filter(Boolean).join(' · ')
  $('status').textContent=''
  tabs(true)
  count()
}
input.oninput=()=>{count();$('status').textContent=''}
$('clear').onclick=()=>setText('')
$('example').onclick=()=>{
  if(input.value && !confirm('Replace the current text with the sample?')) return
  setText('Getting started with the team handbook\n\nWe moved the the handbook to Github so everyone can suggest changes.\n\nSimply click the edit button to propose an update. For instructions, [click here](https://example.org/guide).\n\nOur onboarding team will review your change within two working days.','Sample draft','md')
}
async function choose(file){
  if(!file || loading || run.disabled) return
  loading=run.disabled=true
  $('status').textContent='Reading file…'
  try {
    const doc=await readFile(file)
    setText(doc.text,file.name,doc.ext,doc.note)
  } catch(e) {
    $('status').textContent=`${e.message} Try pasting the text if the file cannot be opened.`
  } finally {
    loading=run.disabled=false
    $('file').value=''
  }
}
$('file').onchange=e=>choose(e.target.files[0])
window.ondragover=e=>{e.preventDefault();$('start').classList.add('drag')}
window.ondragleave=()=>$('start').classList.remove('drag')
window.ondrop=e=>{
  e.preventDefault()
  window.ondragleave()
  if(!$('start').hidden) choose(e.dataTransfer.files[0])
}
function unlock(){
  $('fix').disabled=$('download').disabled=run.disabled=$('rooms').disabled=$('product').disabled=$('domain').disabled=input.disabled=profile.disabled=$('clear').disabled=$('example').disabled=false
  $('status').textContent=''
}
function error(message){
  unlock()
  $('status').textContent=message
  worker?.terminate()
  worker=null
}
function check(){
  if(loading||run.disabled) return
  if(!input.value.trim()){
    $('status').textContent='Paste some text or open a document first.'
    return
  }
  if(input.value.length>500000){
    $('status').textContent='Please check one section at a time, up to 500,000 characters.'
    return
  }
  const rooms=roomSettings()
  if(rooms===undefined) return
  if(!worker) startWorker()
  $('fix').disabled=$('download').disabled=run.disabled=$('rooms').disabled=$('product').disabled=$('domain').disabled=input.disabled=profile.disabled=$('clear').disabled=$('example').disabled=true
  $('status').textContent='Checking locally… The first run may take a few seconds.'
  worker.postMessage({id:++serial,text:input.value,profile:profile.value,rooms,disabled:[...skipped()]})
}

function roomSettings(){
  if(!$('rooms').checked) return null
  let domain=$('domain').value.trim()
  if(domain){
    try{
      domain=new URL(/^https?:\/\//i.test(domain)?domain:`https://${domain}`).hostname.replace(/^www\./,'')
      if(!domain.includes('.')) throw new Error()
    } catch {
      $('status').textContent='Enter a website such as example.com or leave it blank.'
      $('domain').focus()
      return
    }
  }
  return {product:$('product').value.trim(),domain}
}

function startWorker(){
  worker=new Worker('./check.js')
  worker.onerror=()=>error('Could not start the checker. Refresh the page to retry.')
  worker.onmessage=({data})=>{
    if(data.error) return error(data.error)
    if(data.id!==serial) return
    unlock()
    report=data.report
    report.file=fileName||'Pasted text'
    report.excluded=[...skipped()]
    render()
  }
}

function skipped(){
  const skip=new Set(disabled)
  if(['docx','odt','pdf'].includes(ext)) ['link-text','image-alt-text'].forEach(id=>{skip.add(id)})
  if(ext==='pdf') ['headings','release-heading','getting-started'].forEach(id=>{skip.add(id)})
  return skip
}
run.onclick=check
$('back').onclick=()=>{
  $('results').hidden=true
  $('start').hidden=false
  tabs(true)
}
$('reset').onclick=()=>{disabled.clear();check()}
function render(){
  $('results').hidden=false
  $('start').hidden=true
  const findings=report.results.flatMap(r=>r.findings.map(f=>({...f,rule:r.id,level:r.level,severity:r.severity})))
  findings.sort((a,b)=>(a.line||Infinity)-(b.line||Infinity))
  $('summary').textContent=findings.length?`${findings.length} finding${findings.length===1?'':'s'} to review`:'No issues found'
  $('meta').textContent=[report.file,profile.selectedOptions[0].text,`${report.metrics.word_count} words`,
    report.excluded.length?`Excluded rules — ${report.excluded.join(', ')}`:''].filter(Boolean).join(' · ')
  $('reset').hidden=!disabled.size
  const source=$('source'),list=$('list')
  source.replaceChildren()
  list.replaceChildren()
  const goToLine=documentView(source,input.value,findings)
  reportRows=analysis($('analysis'),report,goToLine)
  findingsView(list,findings,goToLine,id=>{disabled.add(id);check()})
  $('summary').focus({preventScroll:true})
  window.scrollTo(0,0)
}
function reportText(){
  const rows=['Docu Lint', $('meta').textContent, $('summary').textContent,'',...reportRows,'','Findings']
  for(const r of report.results) for(const f of r.findings){
    rows.push(`${f.line?`Line ${f.line}`:'Document'} · ${r.severity} · ${r.id} · ${f.match||''}`,f.message)
    if(f.replacement!=null) rows.push(`Suggested edit: ${f.replacement||'Remove this phrase'}`)
    rows.push('')
  }
  return rows.join('\n')
}
setupAgent(()=>editingPrompt(input.value,reportText()))
$('download').onclick=()=>{
  const url=URL.createObjectURL(new Blob([reportText()],{type:'text/plain;charset=utf-8'}))
  const link=document.createElement('a')
  link.download='docu-lint-report.txt'
  link.href=url
  link.click()
  setTimeout(()=>URL.revokeObjectURL(url),1000)
}
