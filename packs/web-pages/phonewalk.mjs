// Walks a built web page the way a finger on a phone does: scrolls, taps, turns the phone, enlarges the text.
// OPTIONAL. It installs nothing and opens nothing outside the site.
// Usage: node phonewalk.mjs <folder of built pages | http://localhost...> [--out DIR] [--json]
// Ends 0 when it looked and found nothing, 1 when it found something, 2 when NOT CHECKED.
import { createReadStream, existsSync, mkdirSync, mkdtempSync, realpathSync, writeFileSync } from 'node:fs'
import { readdir, realpath, stat } from 'node:fs/promises'
import { createServer } from 'node:http'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { basename, dirname, extname, join, relative, resolve, sep } from 'node:path'

const USAGE = 'usage: node phonewalk.mjs <folder of built pages | http://localhost...> [--out DIR] [--json]'
const INSTALL = '`npm i -D playwright && npx playwright install chromium webkit` adds it, and whether to run that is your choice.'
const SIZES = [{ width: 390, height: 844 }, { width: 360, height: 780 }]
const MOST_PAGES = 30
const MOST_TAPS = 25 // on one page at one size
const MOST_OF_A_KIND = 8 // on one page at one size
const TOTAL_MS = 420000
const PAGE_MS = 90000 // one page at one size
// Tapping these may change something that cannot be undone.
const LEFT_ALONE = /log[\s_-]?out|sign[\s_-]?out|delete|remove|destroy|unsubscribe|deactivate/i
const TYPES = {
  '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8', '.json': 'application/json', '.svg': 'image/svg+xml',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp',
  '.avif': 'image/avif', '.ico': 'image/x-icon', '.woff': 'font/woff', '.woff2': 'font/woff2', '.pdf': 'application/pdf',
  '.mp4': 'video/mp4', '.webm': 'video/webm', '.wasm': 'application/wasm', '.webmanifest': 'application/manifest+json',
}

const report = { checked: false, browsers: { chromium: 'not there', webkit: 'not there' }, pages: [], findings: [] }
const notes = []
let asJson = false
let out = null

/** Prints the result and ends. `why` is given when the site was NOT CHECKED. */
function finish(why) {
  report.checked = !why
  if (why) report.why = `NOT CHECKED: ${why}`
  const text = JSON.stringify(report, null, 2)
  if (out) {
    try { writeFileSync(join(out, 'report.json'), text) } catch (error) { notes.push(`report.json not written: ${error.code}`) }
  }
  let said = ''
  if (asJson) said = text + '\n'
  else {
    const lines = new Map()
    for (const f of report.findings) {
      const key = `${f.kind}\n${f.page}\n${f.where}`
      if (!lines.has(key)) lines.set(key, { ...f, at: new Set() })
      lines.get(key).at.add(`${f.browser} ${f.width}`)
    }
    for (const f of lines.values()) said += `${f.kind} ${f.page} (${[...f.at].join(', ')}) at ${f.where || '(page)'}: ${f.words} [${f.picture}]\n`
    for (const note of notes) said += note + '\n'
    said += `Browsers: ${Object.entries(report.browsers).map(([name, how]) => `${name} ${how}`).join(', ')}.\n`
    if (why) said += `${report.why}\n`
    else said += `${lines.size ? `${lines.size} finding(s)` : 'Nothing found by these checks'} on ${report.pages.length} page(s).\n`
    if (out) said += `Pictures and report.json: ${out}\n`
  }
  if (why && asJson) process.stderr.write(report.why + '\n')
  process.stdout.write(said, () => process.exit(why ? 2 : report.findings.length ? 1 : 0))
}

/** A package of the project this is run from (or on NODE_PATH), or null. */
function borrowed(...names) {
  const need = createRequire(join(process.cwd(), 'phonewalk.js'))
  for (const name of names) {
    try {
      return need(need.resolve(name))
    } catch (error) {
      if (error.code !== 'MODULE_NOT_FOUND') throw error
    }
  }
  return null
}

const within = (root, file) => file === root || file.startsWith(root.endsWith(sep) ? root : root + sep)

/** Serves the folder, GET and HEAD only. A link or ".." that leads out of the folder finds nothing. */
async function serve(root) {
  const server = createServer(async (request, response) => {
    if (!['GET', 'HEAD'].includes(request.method)) return response.writeHead(405).end()
    try {
      const asked = resolve(root, '.' + decodeURIComponent(new URL(request.url, 'http://x').pathname))
      for (const one of [asked, join(asked, 'index.html'), asked + '.html']) {
        const real = await realpath(one).catch(() => null)
        if (!real || !within(root, real) || !(await stat(real)).isFile()) continue
        response.writeHead(200, { 'Content-Type': TYPES[extname(real).toLowerCase()] ?? 'application/octet-stream' })
        if (request.method === 'HEAD') return response.end()
        return createReadStream(real).on('error', () => response.destroy()).pipe(response)
      }
    } catch { /* an address that cannot be read is not found */ }
    response.writeHead(404).end('Not found')
  })
  await new Promise((done) => server.listen(0, '127.0.0.1', done))
  return server
}

async function pagesIn(root) {
  const found = []
  for (const entry of await readdir(root, { recursive: true, withFileTypes: true })) {
    if (!entry.isFile() || !/\.html$/i.test(entry.name)) continue
    const file = relative(root, join(entry.parentPath ?? entry.path, entry.name)).split(sep).join('/')
    if (!file.split('/').includes('node_modules')) found.push('/' + file.split('/').map(encodeURIComponent).join('/'))
  }
  return found.sort()
}

// ---- run inside every page, before its own scripts ----

function helpers() {
  delete window.RTCPeerConnection // it would reach other hosts past the request rules
  delete window.webkitRTCPeerConnection
  const h = (window.__walk = { shift: 0, shifted: null, worst: 0 })
  try {
    new PerformanceObserver((list) => {
      for (const entry of list.getEntries()) {
        if (entry.hadRecentInput) continue
        h.shift += entry.value
        const node = entry.sources?.[0]?.node
        if (node && entry.value > h.worst) { h.worst = entry.value; h.shifted = node.nodeType === 1 ? node : node.parentElement }
      }
    }).observe({ type: 'layout-shift', buffered: true })
  } catch { /* only Chromium measures this */ }

  h.path = (element) => {
    const parts = []
    for (let e = element; e && e.nodeType === 1; e = e.parentElement) {
      if (e.id) { parts.unshift('#' + CSS.escape(e.id)); break }
      const tag = e.localName
      if (tag === 'body' || tag === 'html') { parts.unshift(tag); break }
      const same = [...e.parentElement.children].filter((c) => c.localName === tag)
      parts.unshift(same.length > 1 ? `${tag}:nth-of-type(${same.indexOf(e) + 1})` : tag)
    }
    return parts.join(' > ')
  }
  h.shown = (e) => {
    if (!e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return false
    const box = e.getBoundingClientRect()
    return box.width > 1 && box.height > 1
  }
  h.words = (e) => (e.innerText || e.getAttribute('aria-label') || e.getAttribute('value') || e.localName).replace(/\s+/g, ' ').trim().slice(0, 40)
  /** Text nodes a reader can see, with the box each is drawn in. */
  h.texts = () => {
    const found = []
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
    const range = document.createRange()
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const element = node.parentElement
      if (!node.textContent.trim() || !element || element.closest('script, style, noscript, svg') || !h.shown(element)) continue
      range.selectNodeContents(node)
      const box = range.getBoundingClientRect()
      if (box.width > 1 && box.height > 1 && box.right > 0) found.push({ element, box, text: node.textContent.replace(/\s+/g, ' ').trim().slice(0, 40) })
    }
    return found
  }
  h.targets = 'a[href], button, summary, select, textarea, input:not([type=hidden]), [role=button], [role=menuitem], [role=tab], [onclick]'
}

/** Everything that can be read from the page as it stands. */
async function measure({ width, height, failed }) {
  const h = window.__walk
  const found = []
  const add = (kind, element, words) => found.push({ kind, where: element ? h.path(element) : '', words })
  const root = document.documentElement
  const texts = h.texts()

  const scrollsItself = (e) => {
    for (let a = e.parentElement; a && a !== document.body && a !== root; a = a.parentElement) {
      if (getComputedStyle(a).overflowX !== 'visible') return true
    }
    return false
  }
  const offScreen = (e, box) => {
    if (box.left < width) return false
    for (let a = e; a; a = a.parentElement) if (getComputedStyle(a).position === 'fixed') return true // a closed drawer
    return false
  }
  const wide = new Set()
  for (const e of document.body.querySelectorAll('*')) {
    if (e.closest('svg') !== null && e.localName !== 'svg') continue
    if (!h.shown(e)) continue
    const box = e.getBoundingClientRect()
    // A bar pinned to both edges only follows the width something else gave the page.
    if (innerWidth > width + 1 && getComputedStyle(e).position === 'fixed' && box.left <= 0 && box.right <= innerWidth + 1) continue
    if (box.right + scrollX > width + 1 && !scrollsItself(e) && !offScreen(e, box)) wide.add(e)
  }
  for (const { element, box } of texts) {
    if (box.right + scrollX > width + 1 && !scrollsItself(element) && !offScreen(element, box)
      && getComputedStyle(element).overflowX === 'visible') wide.add(element)
  }
  for (const e of wide) {
    let inside = false
    for (let a = e.parentElement; a; a = a.parentElement) if (wide.has(a)) inside = true
    if (!inside) add('wide', e, `wider than the ${width}px screen, ends at ${Math.round(e.getBoundingClientRect().right + scrollX)}px`)
  }

  const cut = new Set()
  for (const { element, box, text } of texts) {
    for (let a = element; a && a !== document.body && a !== root; a = a.parentElement) {
      const style = getComputedStyle(a)
      const hidesX = /hidden|clip/.test(style.overflowX)
      const hidesY = /hidden|clip/.test(style.overflowY)
      if (/auto|scroll/.test(style.overflowX + style.overflowY)) break
      if ((!hidesX && !hidesY) || a.clientWidth <= 1 || a.clientHeight <= 1) continue
      const edge = a.getBoundingClientRect()
      const x = hidesX && a.scrollWidth > a.clientWidth + 1 && box.right > edge.right + 1 && box.left < edge.right
      const y = hidesY && a.scrollHeight > a.clientHeight + 2 && box.bottom > edge.bottom + 3 && box.top >= edge.top - 1
      if ((x || y) && !cut.has(a)) { cut.add(a); add('cut-text', a, `text is cut off: "${text}"`) }
    }
  }

  // Fixed or sticky things: at the very top and the very bottom nothing can be scrolled out from under them.
  const held = [...document.body.querySelectorAll('*')].filter((e) => /fixed|sticky/.test(getComputedStyle(e).position) && h.shown(e))
  const covering = new Set()
  for (const e of held) {
    const b = e.getBoundingClientRect()
    const area = Math.max(0, Math.min(b.right, width) - Math.max(b.left, 0)) * Math.max(0, Math.min(b.bottom, height) - Math.max(b.top, 0))
    if (area > 0.4 * width * height) { covering.add(e); add('covers', e, `covers ${Math.round((100 * area) / (width * height))}% of the screen`) }
  }
  if (held.length) {
    const content = [...texts.map((t) => t.element), ...document.querySelectorAll('a[href], button, input, select, textarea, img')]
    for (const at of [0, root.scrollHeight]) {
      window.scrollTo({ top: at, behavior: 'instant' })
      await new Promise((done) => setTimeout(done, 100))
      for (const e of content) {
        if (!h.shown(e)) continue
        const b = e.getClientRects()[0]
        if (!b) continue
        const x = b.left + Math.min(b.width / 2, 20)
        const y = b.top + b.height / 2
        const hit = x >= 0 && x < innerWidth && y >= 0 && y < innerHeight && document.elementFromPoint(x, y)
        const over = hit && held.find((f) => f.contains(hit) && !f.contains(e) && !e.contains(f))
        // On a page that scrolls, a bar at the top traps only what is at the very top, and one at the bottom the very end.
        if (over && root.scrollHeight > innerHeight + 1) {
          const bar = over.getBoundingClientRect()
          if ((at === 0) !== ((bar.top + bar.bottom) / 2 <= innerHeight / 2)) continue
        }
        if (over && !covering.has(over)) { covering.add(over); add('covers', over, `covers "${h.words(e)}", which cannot be scrolled out from under it`) }
      }
    }
    window.scrollTo({ top: 0, behavior: 'instant' })
  }
  const small = new Set()
  for (const { element, text } of texts) {
    const block = element.closest('p, li')
    const size = parseFloat(getComputedStyle(element).fontSize)
    if (block && !small.has(block) && size < 15.9 && !element.closest('sup, sub')) {
      small.add(block)
      add('small-text', block, `words at ${+size.toFixed(1)}px, under 16: "${text}"`)
    }
  }

  for (const e of document.querySelectorAll(h.targets)) {
    if (!h.shown(e) || e.disabled) continue
    let box = e.getBoundingClientRect()
    if (box.right + scrollX <= 0 || box.bottom + scrollY <= 0) continue
    for (const label of e.labels ?? []) {
      const other = label.getBoundingClientRect()
      if (other.width * other.height > box.width * box.height) box = other
    }
    if (box.width >= 43.5 && box.height >= 43.5) continue
    if (e.localName === 'a' && getComputedStyle(e).display === 'inline') {
      let block = e.parentElement
      while (block.parentElement && getComputedStyle(block).display === 'inline') block = block.parentElement
      const others = [...block.childNodes].filter((n) => n.nodeType === 3 || (n.nodeType === 1 && !n.matches('a, button') && !n.contains(e)))
      if (others.map((n) => n.textContent).join('').replace(/[^\p{L}\p{N}]+/gu, '').length > 1) continue // inside a sentence
    }
    add('small-target', e, `${Math.round(box.width)}x${Math.round(box.height)}px, under 44x44: "${h.words(e)}"`)
  }

  for (const image of document.images) {
    const src = image.currentSrc || image.src
    if (!src || !(src.startsWith(location.origin + '/') || src.startsWith('data:'))) continue
    if (image.complete && image.naturalWidth === 0 && !(await image.decode().then(() => true, () => false))) {
      add('missing-picture', image, `picture did not load: ${src.startsWith('data:') ? 'a data: address' : new URL(src).pathname}`)
    }
  }
  for (const e of document.querySelectorAll('*')) {
    for (const [, url] of getComputedStyle(e).backgroundImage.matchAll(/url\("([^"]*)"\)/g)) {
      if (failed.includes(url)) add('missing-picture', e, `background picture did not load: ${new URL(url).pathname}`)
    }
  }
  if (h.shift > 0.1) add('jump', h.shifted, `the page jumped while loading (layout shift ${h.shift.toFixed(2)}; measured in Chromium only)`)
  return found
}

function enlarge() {
  const all = [...document.querySelectorAll('body, body *')]
  const sizes = all.map((e) => parseFloat(getComputedStyle(e).fontSize))
  all.forEach((e, i) => e.style?.setProperty('font-size', `${sizes[i] * 1.5}px`, 'important'))
}

/** What can be tapped now. */
function controls() {
  const h = window.__walk
  return [...document.querySelectorAll('a[href], button, summary, [role=button], [onclick], input[type=button], input[type=submit], input[type=reset]')]
    .filter((e) => h.shown(e) && !e.disabled && e.localName !== 'body')
    .map((e) => {
      const link = e.closest('a[href]')
      const away = link && (!/^https?:$/.test(link.protocol) ? !/^javascript:$/.test(link.protocol) : link.origin !== location.origin)
      const about = [h.words(e), e.getAttribute('aria-label'), e.title, e.id, e.getAttribute('name'), e.getAttribute('formaction'),
        e.form?.getAttribute('action'), link?.getAttribute('href')].join(' ')
      return { where: h.path(e), name: h.words(e), about, away: !!away }
    })
}

/** How the page looks to the eye, roughly, and the large layers lying over it. */
function glance({ width, height }) {
  const h = window.__walk
  let look = ''
  const layers = []
  for (const e of document.body.querySelectorAll('*')) {
    if (!h.shown(e)) continue
    const box = e.getBoundingClientRect()
    const style = getComputedStyle(e)
    look += `${Math.round(box.left + scrollX)},${Math.round(box.top + scrollY)},${Math.round(box.width)},${Math.round(box.height)},${style.opacity};`
    const seen = Math.max(0, Math.min(box.right, width) - Math.max(box.left, 0)) * Math.max(0, Math.min(box.bottom, height) - Math.max(box.top, 0))
    // A modal dialog shuts off the whole page behind it, however small its box.
    if (e.matches('dialog:modal') || ((/fixed|absolute/.test(style.position) || e.matches('dialog, [role=dialog]')) && seen > 0.25 * width * height)) layers.push(h.path(e))
  }
  return { look, layers, scroll: `${Math.round(scrollX)},${Math.round(scrollY)}`, url: location.href,
    field: document.activeElement?.matches('input, textarea, select, [contenteditable]') ? h.path(document.activeElement) : '' }
}

// ---- the walk ----

let deadline = 0
let origin = ''
const pictures = new Map()

/** One page, one browser, one size. */
async function walk(browser, name, path, size, links) {
  const context = await browser.newContext({ viewport: size, isMobile: true, hasTouch: true, serviceWorkers: 'block', acceptDownloads: false })
  const stopAt = setTimeout(() => context.close().catch(() => {}), Math.max(1000, Math.min(PAGE_MS, deadline - Date.now())))
  try {
    context.setDefaultTimeout(8000)
    let events = 0
    let blocked = 0
    let errors = []
    let failed = []
    const ours = (url) => url.startsWith(origin + '/') || /^(data|blob|about):/.test(url)
    await context.route('**/*', (route) => {
      const request = route.request()
      if (ours(request.url()) && ['GET', 'HEAD'].includes(request.method())) return route.continue()
      blocked += 1
      events += 1
      return route.abort('aborted')
    })
    await context.routeWebSocket?.(/.*/, (socket) => { events += 1; socket.close() })
    await context.addInitScript(helpers)
    const page = await context.newPage()
    context.on('page', (other) => { if (other !== page) { events += 1; other.close().catch(() => {}) } })
    page.on('dialog', (dialog) => { events += 1; dialog.dismiss().catch(() => {}) })
    page.on('download', () => { events += 1 })
    page.on('filechooser', () => { events += 1 })
    page.on('request', () => { events += 1 })
    page.on('pageerror', (error) => errors.push(error.message))
    page.on('console', (message) => {
      if (message.type() === 'error' && !/^Failed to load resource/.test(message.text())) errors.push(message.text())
    })
    page.on('requestfailed', (request) => { if (ours(request.url())) failed.push(request.url()) })
    page.on('response', (response) => {
      if (response.status() < 400 || !ours(response.url())) return
      failed.push(response.url())
      const at = new URL(response.url()).pathname
      if (!['image', 'document', 'media'].includes(response.request().resourceType()) && at !== '/favicon.ico') errors.push(`request failed (${response.status()}): ${at}`)
    })

    const open = async () => {
      const response = await page.goto(origin + path, { waitUntil: 'load', timeout: 15000 })
      if (response && response.status() >= 400) throw new Error(`the page answers ${response.status()}`)
      if (!page.url().startsWith(origin + '/')) throw new Error('the page leads off the site')
      await page.waitForLoadState('networkidle', { timeout: 2000 }).catch(() => {})
      // Until the page has been still for a while: a late banner must not pass for what a tap did.
      await page.evaluate(() => new Promise((done) => {
        let still = setTimeout(done, 600)
        new MutationObserver(() => { clearTimeout(still); still = setTimeout(done, 600) })
          .observe(document.documentElement, { subtree: true, childList: true })
        setTimeout(done, 2500)
      }))
    }
    const counts = new Map()
    const note = async (kind, where, words) => {
      const id = [kind, path, where, name, size.width].join('\n')
      if (report.findings.some((f) => [f.kind, f.page, f.where, f.browser, f.width].join('\n') === id)) return
      const count = (counts.get(kind) ?? 0) + 1
      counts.set(kind, count)
      if (count > MOST_OF_A_KIND) {
        if (count === MOST_OF_A_KIND + 1) notes.push(`Capped: more "${kind}" on ${path} (${name} ${size.width}) than the ${MOST_OF_A_KIND} listed.`)
        return
      }
      const key = [kind, path, where, name, size.width].join('\n')
      let picture = pictures.get(key)
      if (!picture) {
        picture = `${String(pictures.size + 1).padStart(3, '0')}-${kind}-${name}-${size.width}.png`
        pictures.set(key, picture)
        await page.evaluate((where) => {
          const e = where && document.querySelector(where)
          if (!e) return
          e.scrollIntoView({ block: 'center', behavior: 'instant' })
          window.__was = e.style.outline
          e.style.outline = '3px solid #e0007a'
        }, where).catch(() => {})
        await page.screenshot({ path: join(out, picture), timeout: 5000 }).catch(() => { picture = '' })
        await page.evaluate((where) => { const e = where && document.querySelector(where); if (e) e.style.outline = window.__was }, where).catch(() => {})
      }
      report.findings.push({ kind, page: path, width: size.width, browser: name, where, words, picture })
    }

    const upright = new Set()
    const check = async (box, when) => {
      const found = await page.evaluate(measure, { ...box, failed })
      for (const { kind, where, words } of found) {
        // Enlarging the text moves the page itself: that is this script's doing, not a jump while loading.
        if (kind === 'jump' && when === 'with the text enlarged') continue
        if (!when) upright.add(kind + where)
        else if (upright.has(kind + where)) continue
        await note(kind, where, when ? `${words} (only ${when})` : words)
      }
    }

    // As it loads, scrolled to the bottom and back.
    await open()
    await page.evaluate(async () => {
      for (let y = 0, n = 0; y < document.documentElement.scrollHeight && n < 60; y += innerHeight * 0.8, n += 1) {
        window.scrollTo({ top: y, behavior: 'instant' })
        await new Promise((done) => setTimeout(done, 60))
      }
      window.scrollTo({ top: 0, behavior: 'instant' })
    })
    await page.waitForTimeout(300)
    await check(size)
    links.push(...await page.evaluate(() => [...document.querySelectorAll('a[href]')].filter((a) => a.origin === location.origin).map((a) => a.pathname + a.search)))
    const loadErrors = [...errors]
    const sayErrors = async (list) => {
      // What this script itself blocked is not the page's fault.
      const real = list.filter((e) => !(blocked && /fetch|load failed|network|ERR_|CORS|access control/i.test(e) && !/^request failed \(/.test(e)))
      if (real.length) await note('console-error', '', [...new Set(real)].slice(0, 3).join(' | ').slice(0, 300))
    }
    await sayErrors(loadErrors)

    // Taps.
    const all = await page.evaluate(controls)
    const safe = all.filter((c) => !c.away && !LEFT_ALONE.test(c.about))
    if (safe.length > MOST_TAPS) notes.push(`Capped: ${MOST_TAPS} of ${safe.length} controls tapped on ${path} (${name} ${size.width}).`)
    let dirty = false
    const state = () => page.evaluate(glance, size)
    const tap = (where) => page.locator(where).first().tap({ timeout: 1200 }).then(() => true, () => false)
    for (const control of safe.slice(0, MOST_TAPS)) {
      if (dirty) await open()
      dirty = false
      errors = []
      await page.locator(control.where).first().scrollIntoViewIfNeeded({ timeout: 1200 }).catch(() => {})
      await page.waitForTimeout(50)
      const before = await state()
      await page.evaluate(() => {
        window.__changed = 0
        new MutationObserver((list) => { window.__changed += list.length }).observe(document.documentElement, { subtree: true, childList: true, attributes: true, characterData: true })
      })
      const count = events
      if (!(await tap(control.where))) continue // covered or moving: not a tap a finger could make
      await page.waitForTimeout(450)
      await page.waitForLoadState('load', { timeout: 5000 }).catch(() => {})
      const after = await state()
      const changed = await page.evaluate(() => window.__changed).catch(() => 1)
      const same = !changed && events === count && ['look', 'scroll', 'url', 'field'].every((k) => before[k] === after[k])
      await sayErrors(errors)
      if (same) {
        await note('dead-tap', control.where, `tapping "${control.name}" changes nothing`)
        continue
      }
      dirty = true
      const opened = after.url.split('#')[0] === before.url.split('#')[0] ? after.layers.filter((l) => !before.layers.includes(l)) : []
      if (!opened.length) continue
      const gone = async () => {
        await page.waitForTimeout(500)
        const now = (await state()).layers
        return !opened.some((l) => now.includes(l))
      }
      let closed = (await tap(control.where)) && (await gone())
      if (!closed) {
        const inside = await page.evaluate((layers) => {
          const h = window.__walk
          return layers.flatMap((layer) => [...(document.querySelector(layer)?.querySelectorAll(h.targets) ?? [])])
            .filter((e) => h.shown(e) && (/close|dismiss|cancel|done|got it|no thanks/i.test(
              [e.innerText, e.getAttribute('aria-label'), e.title, e.id, e.getAttribute('class')].join(' '))
              || /^(ok|x|×|✕|✖)$/i.test((e.innerText ?? '').trim())))
            .map((e) => h.path(e))
        }, opened)
        for (const close of inside.slice(0, 3)) {
          if ((await tap(close)) && (await gone())) { closed = true; break }
        }
      }
      if (!closed) await note('stuck-menu', control.where, `"${control.name}" opens a layer that neither it nor a close control inside closes`)
    }

    // The phone turned, then the text enlarged.
    const turned = { width: size.height, height: size.width }
    await page.setViewportSize(turned)
    await open()
    await check(turned, 'when turned')
    await page.setViewportSize(size)
    await open()
    await page.evaluate(enlarge)
    await page.waitForTimeout(200)
    await check(size, 'with the text enlarged')
  } finally {
    clearTimeout(stopAt)
    await context.close().catch(() => {})
  }
}

/** The real path a folder would have, whether or not it is there yet. */
function real(path) {
  return existsSync(path) ? realpathSync(path) : join(real(dirname(path)), basename(path))
}

async function main() {
  const args = process.argv.slice(2)
  const json = args.indexOf('--json')
  if (json >= 0) { asJson = true; args.splice(json, 1) }
  const at = args.indexOf('--out')
  const wanted = at >= 0 ? args.splice(at, 2)[1] : null
  const from = args[0]
  if (args.length !== 1 || from.startsWith('-') || (at >= 0 && !wanted)) return finish(USAGE)

  let address = null
  if (/^[a-z][a-z0-9+.-]+:\/\//i.test(from)) {
    address = URL.canParse(from) ? new URL(from) : null
    if (!address || !/^https?:$/.test(address.protocol) || !/^(localhost|127\.0\.0\.1|\[::1\]|.+\.localhost)$/.test(address.hostname)) {
      return finish('only a folder or a local address (localhost, 127.0.0.1, [::1] or a name ending in .localhost) is opened.')
    }
  }
  let root = null
  if (!address) {
    if (!(await stat(from).catch(() => null))?.isDirectory()) return finish(`there is no folder ${from}. ${USAGE}`)
    root = realpathSync(from)
  }
  const paths = root ? await pagesIn(root) : [address.pathname + address.search]
  if (!paths.length) return finish(`no .html page is in ${from}.`)

  if (root && within(root, real(resolve(wanted ?? tmpdir())))) return finish('the folder for pictures must not be inside the site folder.')
  if (wanted) mkdirSync(wanted, { recursive: true })
  out = wanted ? realpathSync(wanted) : mkdtempSync(join(tmpdir(), 'phonewalk-'))

  const playwright = borrowed('playwright', '@playwright/test', 'playwright-core')
  if (!playwright) return finish(`Playwright is not in this project: ${INSTALL}`)

  const server = root ? await serve(root) : null
  origin = root ? `http://127.0.0.1:${server.address().port}` : address.origin
  // A dead proxy for every host but the site's, so that a redirect cannot leave either.
  const browsers = []
  for (const name of ['chromium', 'webkit']) {
    // Chromium sends loopback hosts to the proxy only when told to, and must be told before the one bypass.
    const bypass = `${name === 'chromium' ? '<-loopback>,' : ''}${new URL(origin).host}`
    const proxy = { server: 'http://127.0.0.1:9', bypass }
    const options = { headless: true, proxy, timeout: 20000, args: name === 'chromium' ? ['--force-webrtc-ip-handling-policy=disable_non_proxied_udp'] : [] }
    const browser = await playwright[name]?.launch(options).catch(() => null)
    if (browser) { browsers.push([name, browser]); report.browsers[name] = 'checked' }
  }
  if (!browsers.length) return finish(`no browser of Playwright's starts here: ${INSTALL}`)
  notes.push(`Page jumps while loading are measured in Chromium only${report.browsers.chromium === 'checked' ? '' : ', so they were not looked for'}.`)

  deadline = Date.now() + TOTAL_MS
  setTimeout(() => finish('the walk did not end in time.'), TOTAL_MS + 20000).unref()
  const problems = []
  const listed = new Set(paths)
  let more = 0
  for (let i = 0; i < paths.length; i += 1) {
    const path = paths[i]
    if (Date.now() > deadline - 2000) { problems.push(`time ran out after ${i} of ${paths.length} page(s)`); break }
    const links = []
    let loaded = true
    for (const [name, browser] of browsers) {
      for (const size of SIZES) {
        if (!loaded) break
        try {
          await walk(browser, name, path, size, links)
        } catch (error) {
          loaded = false
          problems.push(`${path} could not be walked to the end (${name} ${size.width}): ${error.message.split('\n')[0]}`)
        }
      }
    }
    if (loaded) report.pages.push(path)
    if (!address) continue
    for (const link of new Set(links)) {
      if (listed.has(link) || LEFT_ALONE.test(link) || /\.(?!html?($|\?))[a-z0-9]{2,5}($|\?)/i.test(link)) continue
      listed.add(link)
      if (paths.length < MOST_PAGES) paths.push(link)
      else more += 1
    }
  }
  if (more) notes.push(`Capped: ${more} linked page(s) beyond the first ${MOST_PAGES} were not walked.`)
  if (report.browsers.webkit !== 'checked') {
    notes.push('WebKit (the engine of iPhone browsers) was not there and was not looked at.')
    // Nothing found by one engine of two is not a clean result.
    if (!report.findings.length) problems.push(`WebKit was not looked at, so this is not a clean result: ${INSTALL}`)
  }
  for (const [, browser] of browsers) await browser.close().catch(() => {})
  server?.close()
  finish(problems.length ? problems.join('; ') : undefined)
}

await main().catch((error) => finish(`could not look: ${error.message.split('\n')[0]}`))
