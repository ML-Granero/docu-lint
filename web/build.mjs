// Copy only public assets and the generic engine. Never include site.json or drafts.
import {copyFileSync, mkdirSync, readFileSync, readdirSync, writeFileSync} from 'node:fs'
mkdirSync('docs/lib', {recursive:true})
function asset(path, name = path.split('/').pop()) {
  copyFileSync(`node_modules/${path}`, `docs/lib/${name}`)
}
for (const file of ['pyodide.js','pyodide.asm.js','pyodide.asm.wasm','pyodide-lock.json','python_stdlib.zip'])
  asset(`pyodide/${file}`)
for (const file of ['pdf.min.mjs','pdf.worker.min.mjs']) asset(`pdfjs-dist/build/${file}`)
asset('fflate/esm/browser.js','fflate.js')
for (const font of ['dm-sans','newsreader']) {
  asset(`@fontsource-variable/${font}/files/${font}-latin-wght-normal.woff2`,`${font}.woff2`)
  asset(`@fontsource-variable/${font}/LICENSE`,`${font}-LICENSE.txt`)
}
for (const pkg of ['fflate','pdfjs-dist']) asset(`${pkg}/LICENSE`,`${pkg}-LICENSE.txt`)
const paths = ['rooms.py','rooms_parse.py','rooms_score.py','rooms_suggest.py','rooms.json']
  .map(f=>`plugins/rooms/${f}`).concat(['lint.py','rules.json','profiles.json',
  ...readdirSync('lint/engine').filter(f=>f.endsWith('.py')).map(f=>`engine/${f}`)])
writeFileSync('docs/engine.json',JSON.stringify(Object.fromEntries(
  paths.map(f=>[f,readFileSync(`lint/${f}`,'utf8')]))))
