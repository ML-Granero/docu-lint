import {badge} from './analysis.js'

function add(parent,tag,text){
  const el=document.createElement(tag)
  el.textContent=text
  parent.append(el)
  return el
}
export function documentView(source,text,findings){
  const byLine=new Map()
  for(const f of findings){
    if(!byLine.has(f.line)) byLine.set(f.line,[])
    byLine.get(f.line).push(f)
  }
  const lines=text.split('\n').map((line,i)=>{
    const el=add(source,'div','')
    let end=0
    const chars=Array.from(line)
    for(const f of (byLine.get(i+1)||[]).sort((a,b)=>a.col-b.col)){
      if(f.col==null||!f.match||f.col<end) continue
      el.append(chars.slice(end,f.col).join(''))
      end=f.col+Array.from(f.match).length
      add(el,'mark',chars.slice(f.col,end).join(''))
    }
    el.append(chars.slice(end).join(''))
    return el
  })
  function goToLine(n){
    source.querySelector('.selected')?.classList.remove('selected')
    const line=lines[n-1]
    if(!line) return
    line.classList.add('selected')
    line.scrollIntoView({block:'center'})
  }
  return goToLine
}

export function findingsView(list,findings,goToLine,disable){
  if(!findings.length) add(list,'p','All active rules passed. Review meaning and accuracy separately.')
  for(const f of findings){
    const item=add(list,'section','')
    if(f.line){
      const jump=add(item,'button',`Line ${f.line} · ${f.match||f.rule}`)
      jump.onclick=()=>goToLine(f.line)
    } else add(item,'strong','Whole document')
    badge(item,f.level,f.severity)
    add(item,'p',f.message)
    if(f.replacement!=null) add(item,'small',`Suggested edit → ${f.replacement||'Remove this phrase'}`)
    const mute=add(item,'button',`Turn off ${f.rule}`)
    mute.className='mute'
    mute.onclick=()=>disable(f.rule)
  }
}
