const grades={green:'Pass',yellow:'Near miss',red:'Needs attention',none:'Skipped'}
const categories={'ai-slop':'Common clichés',format:'Formatting',style:'Style'}
const disclaimer='These patterns also appear in human writing. The score cannot establish authorship or tell you the probability that AI wrote the text.'
const roomNames=['Industry shift','Stakes for readers','Product']
const signals={
  'em-dashes':'Frequent em dashes can interrupt the flow. Try a full stop where a thought ends.',
  'contrast-frames':'Repeated contrasts make the argument predictable. Try stating the main point directly.',
  'ai-vocabulary':'Some familiar buzzwords sound generic. A specific example can make the meaning clearer.',
  staccato:'A run of short sentences can feel choppy. Combine closely related ideas.',
  'uniform-rhythm':'Sentences of similar length can sound monotonous. Vary the pace to emphasize key ideas.',
  transitions:'Repeated formal transitions can distract from the connection between ideas.',
  triads:'Frequent three-part lists can sound rehearsed. Keep the items that add information.',
  reveals:'A question followed by its own answer creates a dramatic pause. Use it sparingly.',
  setups:'Stock introductions can delay the point. See whether the next sentence works on its own.'
}
const credit='Inspired by the Three Rooms training at LEANSTACK, founded by Ash Maurya, author of Running Lean. Docu Lint provides its own scoring.'
const author='https://leanstack.com/'
function el(parent,tag,text=''){
  const node=document.createElement(tag)
  node.textContent=text
  parent.append(node)
  return node
}
export function acknowledge(parent){
  parent.append('Inspired by the Three Rooms training at ')
  const link=el(parent,'a','LEANSTACK')
  link.href=author
  link.target='_blank'
  link.rel='noopener noreferrer'
  parent.append(', founded by Ash Maurya, author of Running Lean. Docu Lint provides its own scoring.')
}
export function badge(parent,level,severity){
  const text=grades[level]||grades.none
  const b=el(parent,'span',severity?`${text} · ${severity}`:text)
  b.className=`grade ${level||'none'}`
}
function panel(parent,title,summary,level){
  const box=el(parent,'details')
  const label=el(box,'summary')
  el(label,'strong',title)
  const value=el(label,'span',summary)
  value.className=`grade ${level||'none'}`
  return box
}
function bar(parent,title,value,tone){
  const row=el(parent,'div')
  row.className='row'
  el(row,'strong',title)
  el(row,'span',`${value}%`)
  const meter=el(parent,'progress')
  meter.max=100
  meter.value=value
  meter.className=tone
  meter.setAttribute('aria-label',title)
}
function locationLinks(parent,lines,jump){
  for(const n of [...new Set(lines)].slice(0,5)){
    el(parent,'button',`Line ${n}`).onclick=()=>jump(n)
  }
}
function mixText(mix){
  return roomNames.map((name,i)=>`${name} ${mix[i+1]}%`).join(' · ')
}
export function analysis(parent,report,jump){
  parent.replaceChildren()
  const rows=[]
  categoriesPanel(parent,report,rows)
  aiPanel(parent,report.ai_likeness,rows,jump)
  if(report.rooms) roomsPanel(parent,report.rooms,rows,jump)
  return rows
}

function categoriesPanel(parent,report,rows){
  const cards=el(parent,'div')
  cards.className='cards'
  for(const [key,v] of Object.entries(report.summary)){
    const title=categories[key]||key
    const score=`${v.passed}/${v.total} passed`
    const card=panel(cards,title,score,v.level)
    rows.push(`${title} · ${score}`)
    for(const rule of report.results.filter(r=>r.category===key)){
      const row=el(card,'div')
      row.className='row rule'
      el(row,'span',rule.id.replaceAll('-',' '))
      badge(row,rule.level)
      rows.push(`  ${rule.id} — ${grades[rule.level]||grades.none}`)
    }
  }
}

function aiPanel(parent,ai,rows,jump){
  const score=ai.score===null?'150+ words needed':`${ai.score}/100 · ${ai.band}`
  const detail=panel(parent,'AI-likeness',score,ai.level)
  el(detail,'p',ai.note||'The nine bars show how strongly each pattern appears on the checker’s scale. The overall score weights some patterns more heavily.')
  el(detail,'p',disclaimer)
  el(detail.querySelector('summary'),'small','  ·  Writing patterns only. Cannot determine authorship.')
  rows.push('',`AI-likeness · ${score}`,ai.note||disclaimer)
  const grid=el(detail,'div')
  grid.className='signals'
  for(const s of ai.signals){
    const card=el(grid,'section')
    bar(card,s.label,s.strength,s.level)
    el(card,'p',signals[s.id])
    const lines=s.hits.map(h=>h.line)
    locationLinks(card,lines,jump)
    rows.push(`${s.label} · ${s.strength}% strength`,signals[s.id])
    if(lines.length) rows.push(`Lines ${[...new Set(lines)].join(', ')}`)
  }
}

function roomsPanel(parent,r,rows,jump){
  const box=panel(parent,'Three Rooms',r.level==='not-enough'?'Insufficient evidence':r.level,'none')
  box.open=true
  const settings=[r.options.product,r.options.domain].filter(Boolean).join(' · ')
  if(settings) el(box,'p',settings)
  el(box,'p',r.summary)
  rows.push('','Three Rooms',settings,r.summary)
  if(r.level!=='not-enough'){
    const d=r.details
    const mix=el(box,'div')
    mix.className='signals'
    const questions=['What changed?','Who benefits or loses?','How does your product help?']
    roomNames.forEach((name,i)=>{
      const card=el(mix,'section')
      bar(card,`${i+1}. ${name}`,d.mix[i+1],'room')
      el(card,'p',questions[i])
    })
    rows.push(mixText(d.mix))
    for(const suggestion of r.suggestions){
      const p=el(box,'p',suggestion.text)
      locationLinks(p,suggestion.lines||[],jump)
      rows.push(suggestion.text)
    }
    if(r.minor){el(box,'p',r.minor);rows.push(r.minor)}
    const sections=el(box,'details')
    el(sections,'summary',`Section breakdown · ${d.coverage}% of text matched signals`)
    for(const section of d.sections){
      const label=`${section.title} — ${section.share?mixText(section.mix):'No matching signals'}`
      locationLinks(el(sections,'p',label),[section.line],jump)
      rows.push(label)
    }
  }
  acknowledge(el(box,'p'))
  rows.push(credit,author)
}
