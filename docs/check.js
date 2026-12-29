importScripts('./lib/pyodide.js')
async function init() {
  const py = await loadPyodide({indexURL:new URL('./lib/', location.href).href})
  const files = await (await fetch('./engine.json')).json()
  py.FS.mkdirTree('/app/engine')
  py.FS.mkdirTree('/app/plugins/rooms')
  for (const [name, source] of Object.entries(files)) py.FS.writeFile(`/app/${name}`, source)
  py.runPython(`
import sys, json
sys.path[:0] = ['/app', '/app/plugins/rooms']
import lint
from engine.config import load_rules

def check(profile, disabled, options):
    cfg = load_rules(profile=profile)
    cfg['rules'] = [r for r in cfg['rules'] if r['id'] not in disabled]
    report = lint.run('/input.md', cfg)
    if options is not None:
        import rooms
        settings = rooms.load_settings(**options)
        # Pasted drafts do not have a published slug or a campaign tracking policy.
        for rule in settings['checks']['3']:
            if rule['id'] == 'tracking-link':
                rule.update(type='families', families=['r3-cta'], min=1,
                            message='Give the reader a clear next step, such as trying the feature.')
        lines = lint.text.read_text('/input.md').splitlines()
        report['rooms'] = rooms.analyze(lines, '', settings)
        report['rooms']['options'] = options
    return json.dumps(report)
`)
  postMessage({profiles:JSON.parse(files['profiles.json'])})
  return py
}
const ready = init().catch(e=>{console.error(e); postMessage({error:'Could not load the checker. Refresh the page and try again.'})})
self.onmessage = async ({data:{id,text,profile,disabled,rooms}}) => {
  const py = await ready
  if (!py) return
  try {
    py.FS.writeFile('/input.md',text)
    py.globals.set('options',JSON.stringify([profile,disabled,rooms]))
    const report = JSON.parse(py.runPython('check(*json.loads(options))'))
    postMessage({id,report})
  } catch(e) {
    console.error(e)
    postMessage({id,error:'Could not read this document. Try pasting a shorter passage.'})
  } finally {
    py.FS.unlink('/input.md')
  }
}
