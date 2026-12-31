// Builds src/lib/settingsIndex.json: every label, help text, tooltip, option
// and button on the Settings page, grouped by card. The search box reads it,
// so it finds settings inside cards that are closed (closed cards aren't in
// the page). Runs before each build.
import { parse } from '@babel/parser'
import fs from 'fs'
import path from 'path'
import { fileURLToPath } from 'url'

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src')
const START = path.join(root, 'components', 'Settings.jsx')
const TEXT_ATTRS = { label: 1, title: 1, hint: 0, help: 0, sub: 0, subtitle: 0, description: 0, blurb: 0, tooltip: 0, placeholder: 0, 'aria-label': 1, lowLabel: 0, highLabel: 0, offText: 0, text: 0 }
const INLINE = new Set(['span', 'strong', 'b', 'em', 'i', 'code', 'a', 'br', 'sup', 'sub', 'kbd', 'Link', 'u', 'small'])
const SKIP = new Set(['Suspense', 'style', 'script', 'svg'])

const files = new Map()
function load(file) {
  if (files.has(file)) return files.get(file)
  const ast = parse(fs.readFileSync(file, 'utf8'), { sourceType: 'module', plugins: ['jsx'] })
  const info = { file, fns: {}, consts: {}, imports: {}, main: null }
  const take = (d, isDefault) => {
    if (!d) return
    if (d.type === 'FunctionDeclaration') { if (d.id) info.fns[d.id.name] = d; if (isDefault) info.main = d }
    if (d.type === 'VariableDeclaration') for (const v of d.declarations) {
      const src = lazyPath(v.init)
      if (src) info.imports[v.id.name] = { src, name: 'default' }
      else if (v.init && /Function/.test(v.init.type)) info.fns[v.id.name] = v.init
      else if (v.id.name) info.consts[v.id.name] = v.init
    }
  }
  for (const n of ast.program.body) {
    if (n.type === 'ImportDeclaration' && n.source.value.startsWith('.'))
      for (const s of n.specifiers) info.imports[s.local.name] = { src: n.source.value, name: s.type === 'ImportDefaultSpecifier' ? 'default' : s.imported?.name }
    else if (n.type === 'ExportNamedDeclaration') take(n.declaration)
    else if (n.type === 'ExportDefaultDeclaration') take(n.declaration, true)
    else take(n)
  }
  files.set(file, info)
  return info
}
function lazyPath(node) {
  if (node?.type !== 'CallExpression') return null
  const m = JSON.stringify(node, (k, v) => (k === 'loc' ? undefined : v)).match(/"type":"Import".*?"value":"(\.[^"]+)"/)
  return m && node.callee?.name === 'lazy' ? m[1] : null
}
function resolve(info, name) {
  if (info.fns[name]) return [info, info.fns[name]]
  const im = info.imports[name]
  if (!im) return null
  const base = path.resolve(path.dirname(info.file), im.src)
  const file = [base, base + '.jsx', base + '.js'].find(f => fs.existsSync(f) && fs.statSync(f).isFile())
  if (!file) return null
  const t = load(file)
  const fn = im.name === 'default' ? t.main : t.fns[im.name]
  return fn ? [t, fn] : null
}

const index = {}
let card = null
const put = (text, isLabel) => {
  text = text.replace(/\s+/g, ' ').replace(/ ([.,;:!?)])/g, '$1').trim()
  if (!card || text.length < 2 || !/\p{L}{2}/u.test(text)) return
  const list = (index[card] ||= [])
  if (!list.some(e => e[0] === text)) list.push(isLabel ? [text, 1] : [text])
}
const tag = el => el.openingElement.name.name || el.openingElement.name.property?.name || ''
const attr = (el, name) => el.openingElement.attributes.find(a => a.name?.name === name)?.value
// The words inside an expression or element, ignoring what's worked out at run time.
function words(n) {
  if (!n) return ''
  switch (n.type) {
    case 'JSXText': case 'StringLiteral': return n.value + (n.type === 'JSXText' ? '' : ' ')
    case 'TemplateLiteral': return n.quasis.map(q => q.value.cooked).join(' ')
    case 'JSXExpressionContainer': return words(n.expression)
    case 'ConditionalExpression': return `${words(n.consequent)} ${words(n.alternate)} `
    case 'LogicalExpression': return n.operator === '&&' ? words(n.right) : `${words(n.left)} ${words(n.right)}`
    case 'JSXElement': case 'JSXFragment': return n.children.map(words).join('')
    default: return ''
  }
}
const isText = el => el.type === 'JSXElement' && el.children.some(c => c.type === 'JSXText' && c.value.trim() || c.type === 'JSXExpressionContainer')
  && el.children.every(c => c.type !== 'JSXElement' || INLINE.has(tag(c)) || /^[A-Z]/.test(tag(c)) && !c.children.length)

function walk(n, info, stack) {
  if (!n || typeof n !== 'object') return
  if (Array.isArray(n)) { for (const c of n) walk(c, info, stack); return }
  if (!n.type) return
  if (n.type === 'ObjectProperty' && !n.computed) {
    const key = n.key.name || n.key.value
    if (key in TEXT_ATTRS || key === 'desc' || key === 'name') { const t = words(n.value); if (/ |^[A-Z]/.test(t.trim())) put(t, key === 'label' || key === 'title') }
  }
  if (n.type === 'Identifier' && info.consts[n.name] && !stack.includes(n.name) && /^[A-Z_]{3,}$/.test(n.name) && n.name !== 'CARD_KEYWORDS' && n.name !== 'SETTINGS_TABS')
    walk(info.consts[n.name], info, [...stack, n.name])
  if (n.type === 'JSXElement') {
    const t = tag(n)
    if (SKIP.has(t) && t !== 'Suspense') return
    const id = attr(n, 'id')
    const before = card
    const opens = ['Section', 'ExpCard', 'GroupHeader'].includes(t) && id?.type === 'StringLiteral' && !id.value.includes(':')
    if (opens) card = t === 'ExpCard' ? `settings-exp-${id.value}` : id.value
    for (const a of n.openingElement.attributes) {
      if (!a.name) continue
      if (a.name.name in TEXT_ATTRS && a.value) put(words(a.value), TEXT_ATTRS[a.name.name])
      else if (!['className', 'style', 'id', 'key'].includes(a.name.name) && !/^on[A-Z]/.test(a.name.name)) walk(a.value, info, stack)
    }
    if (isText(n)) {
      const cls = words(attr(n, 'className'))
      put(words(n), /^(label|h[2-5]|legend|summary)$/.test(t) || /text-sm/.test(cls) && /font-(medium|semibold)/.test(cls))
      for (const c of n.children) if (c.type === 'JSXExpressionContainer' || c.type === 'JSXElement') walk(c, info, stack)
    } else walk(n.children, info, stack)
    if (/^[A-Z]/.test(t) && !['Section', 'ExpCard', 'GroupHeader', 'Field', 'Slider'].includes(t) && !stack.includes(t)) {
      const hit = resolve(info, t)
      if (hit) walk(hit[1].body, hit[0], [...stack, t])
    }
    if (opens && t !== 'GroupHeader') card = before
    return
  }
  for (const k in n) if (!['loc', 'start', 'end', 'extra', 'leadingComments', 'trailingComments', 'innerComments'].includes(k)) walk(n[k], info, stack)
}

const s = load(START)
walk(s.main.body, s, ['SettingsPage'])
const out = path.join(root, 'lib', 'settingsIndex.json')
fs.writeFileSync(out, '{\n' + Object.entries(index).map(([k, v]) => `${JSON.stringify(k)}: ${JSON.stringify(v)}`).join(',\n') + '\n}\n')
console.log(`[settings-index] ${Object.keys(index).length} cards, ${Object.values(index).flat().length} entries`)
