importScripts('./lib/pyodide.js')
async function init() {
  const py = await loadPyodide({indexURL:new URL('./lib/', location.href).href})
  const files = await (await fetch('./engine.json')).json()
  py.FS.mkdirTree('/app/engine')
  for (const [name, source] of Object.entries(files)) py.FS.writeFile('/app/'+name, source)
  py.runPython(`
import sys, json
sys.path.insert(0, '/app')
import lint
from engine.config import load_rules

def check(profile, disabled):
    cfg = load_rules(profile=profile)
    cfg['rules'] = [r for r in cfg['rules'] if r['id'] not in disabled]
    return json.dumps(lint.run('/input.md', cfg))
`)
  postMessage({profiles:JSON.parse(files['profiles.json'])})
  return py
}
const ready = init().catch(e=>{console.error(e); postMessage({error:'Could not load the checker. Refresh the page and try again.'})})
onmessage = async ({data:{id,text,profile,disabled}}) => {
  const py = await ready
  if (!py) return
  try {
    py.FS.writeFile('/input.md',text)
    py.globals.set('options',JSON.stringify([profile,disabled]))
    const report = JSON.parse(py.runPython('check(*json.loads(options))'))
    postMessage({id,report})
  } catch(e) {
    console.error(e)
    postMessage({id,error:'Could not read this document. Try pasting a shorter passage.'})
  } finally {
    py.FS.unlink('/input.md')
  }
}
