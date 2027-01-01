// Opens each page of a built site, or of a local address, in a headless browser at a phone and a computer size,
// and prints one line for each fault a browser can see. It changes nothing and installs nothing.
// Usage: node look.mjs <folder of built pages | http://localhost...> [--shots <folder>]
// Ends 0 with no fault, 1 with faults, 2 when it could not look.
// Playwright, and axe-core for the accessibility scan, are those of the project it is run from.
// The scan finds only part of WCAG 2.2 A and AA; what it cannot decide is printed as "look yourself".
import { createReadStream } from 'node:fs'
import { mkdir, readdir, stat } from 'node:fs/promises'
import { createServer } from 'node:http'
import { createRequire } from 'node:module'
import { extname, join, relative, resolve, sep } from 'node:path'

const USAGE = 'usage: node look.mjs <folder of built pages | http://localhost...> [--shots <folder>]'
const SIZES = [
  { name: 'phone', width: 390, height: 844, options: { isMobile: true, hasTouch: true } },
  { name: 'computer', width: 1440, height: 900, options: {} },
]
const WIDTHS = [320, 360, 390, 430, 768, 820, 1024]
const MOST_PAGES = 50
const MOST_LINES = 5 // of one kind on one page
const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']
// Following a link is a request. On a running app some requests change things, so these are left alone.
const LEFT_ALONE = /log-?out|sign-?out|delete|remove|destroy|unsubscribe/i
const TYPES = {
  '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8', '.json': 'application/json', '.svg': 'image/svg+xml',
  '.xml': 'application/xml', '.txt': 'text/plain; charset=utf-8', '.png': 'image/png', '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp', '.avif': 'image/avif', '.ico': 'image/x-icon',
  '.woff': 'font/woff', '.woff2': 'font/woff2', '.pdf': 'application/pdf', '.mp4': 'video/mp4', '.webm': 'video/webm',
  '.wasm': 'application/wasm', '.webmanifest': 'application/manifest+json',
}

function stop(message) {
  console.error(message)
  process.exit(2)
}

const args = process.argv.slice(2)
const shotsAt = args.indexOf('--shots')
const shots = shotsAt >= 0 ? args.splice(shotsAt, 2)[1] : null
const from = args[0]
if (args.length !== 1 || from.startsWith('-') || (shotsAt >= 0 && !shots)) stop(USAGE)

/** A package of the project this is run from, or null. */
function borrowed(...names) {
  const need = createRequire(join(process.cwd(), 'look.js'))
  for (const name of names) {
    try {
      return need(need.resolve(name))
    } catch (error) {
      if (error.code !== 'MODULE_NOT_FOUND') throw error
    }
  }
  return null
}

/** Serves a built folder as the usual static hosts do: /a finds a, a/index.html or a.html; 404.html if not. */
async function serve(root) {
  const isFile = async (file) => (await stat(file).catch(() => null))?.isFile() ?? false
  const server = createServer(async (request, response) => {
    let file = null
    try {
      const asked = resolve(root, '.' + decodeURIComponent(new URL(request.url, 'http://x').pathname))
      if (asked === root || asked.startsWith(root + sep)) {
        for (const one of [asked, join(asked, 'index.html'), asked + '.html']) {
          if (await isFile(one)) { file = one; break }
        }
      }
    } catch { /* an address that cannot be read is not found */ }
    let status = 200
    if (!file) {
      status = 404
      file = join(root, '404.html')
      if (!(await isFile(file))) return response.writeHead(404).end('Not found')
    }
    response.writeHead(status, { 'Content-Type': TYPES[extname(file).toLowerCase()] ?? 'application/octet-stream' })
    createReadStream(file).pipe(response)
  })
  await new Promise((done) => server.listen(0, '127.0.0.1', done))
  return server
}

/** Every .html file in the folder, as the address a visitor asks for. */
async function pagesIn(root) {
  const found = []
  for (const entry of await readdir(root, { recursive: true, withFileTypes: true })) {
    if (!entry.isFile() || !entry.name.endsWith('.html')) continue
    const file = relative(root, join(entry.parentPath ?? entry.path, entry.name)).split(sep).join('/')
    if (!file.split('/').includes('node_modules')) found.push(encodeURI('/' + file.replace(/(^|\/)index\.html$/, '$1')))
  }
  return found.sort()
}

// ---- run inside the page ----

/** The visible text, block by block. Boxes that scripts write messages into (dialogs, status lines) are left out. */
function textInPage() {
  const blocks = new Map()
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    let element = node.parentElement
    if (!node.textContent.trim() || !element) continue
    if (element.closest('script, style, noscript, template, dialog, [role=dialog], [role=alertdialog], [role=status], [role=alert], [aria-live]')) continue
    if (!element.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue
    const range = document.createRange()
    range.selectNodeContents(node)
    const box = range.getBoundingClientRect()
    if (box.width <= 1 || box.height <= 1 || box.right + scrollX <= 0 || box.bottom + scrollY <= 0) continue
    while (element.parentElement && getComputedStyle(element).display.startsWith('inline')) element = element.parentElement
    blocks.set(element, (blocks.get(element) ?? '') + node.textContent)
  }
  return [...blocks.values()].map((text) => text.replace(/\s+/g, ' ').trim())
}

/** What can be measured on the page as it stands. */
async function measureInPage(phone) {
  const found = { wide: 0, pictures: [], small: [], taps: [], links: [], anchors: [] }
  const root = document.documentElement
  const held = [root, document.body].some((e) => /hidden|clip/.test(getComputedStyle(e).overflowX))
  if (!held) found.wide = Math.max(0, root.scrollWidth - Math.min(root.clientWidth, window.screen.width))

  for (const image of document.images) {
    if (!image.getAttribute('src') && !image.getAttribute('srcset')) continue
    if (!image.complete || image.naturalWidth > 0) continue
    const drawn = await image.decode().then(() => true, () => false)
    if (!drawn) found.pictures.push(image.currentSrc || image.src)
  }

  for (const link of document.querySelectorAll('a[href]')) {
    const href = link.getAttribute('href').trim()
    if (href.startsWith('#')) {
      const name = decodeURIComponent(href.slice(1))
      if (name && name !== 'top' && !/^[!/]/.test(name) && !document.getElementById(name) && !document.getElementsByName(name).length) {
        found.anchors.push(href)
      }
    } else if (/^https?:$/.test(link.protocol) && link.origin === location.origin) {
      found.links.push(link.href.split('#')[0])
    }
  }
  if (!phone) return found

  const shown = (element) => element.checkVisibility({ opacityProperty: true, visibilityProperty: true })
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const element = node.parentElement
    const text = node.textContent.replace(/\s+/g, ' ').trim()
    // Text drawn inside an SVG is scaled by its picture, so its size here would not be the size seen.
    if (!text || !element || element.closest('sup, sub, svg, script, style, noscript') || !shown(element)) continue
    const size = parseFloat(getComputedStyle(element).fontSize)
    const box = element.getBoundingClientRect()
    if (size < 12 && box.width > 1 && box.height > 1) found.small.push({ size: +size.toFixed(1), text: text.slice(0, 40) })
  }

  // Tap targets, as WCAG 2.5.8 counts them: a small one passes inside a sentence, or with clear room round it.
  const targets = [...document.querySelectorAll('a[href], button, input:not([type=hidden]), select, textarea, summary, [role=button]')]
    .filter((e) => shown(e) && !e.disabled)
    .map((element) => ({ element, box: element.getBoundingClientRect() }))
    .filter(({ box }) => box.width > 1 && box.height > 1 && box.right + scrollX > 0 && box.bottom + scrollY > 0)
  const small = ({ box }) => box.width < 23.5 || box.height < 23.5
  const middle = (box) => [box.x + box.width / 2, box.y + box.height / 2]
  for (const target of targets.filter(small)) {
    const { element, box } = target
    const block = element.parentElement
    if (getComputedStyle(element).display === 'inline' && block.textContent.replace(/\s+/g, '').length > element.textContent.replace(/\s+/g, '').length + 1
      && [...block.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim().length > 1)) continue
    if ([...(element.labels ?? [])].some((label) => label.getBoundingClientRect().height >= 23.5)) continue
    const [x, y] = middle(box)
    const crowded = targets.some((other) => {
      if (other.element === element || other.element.contains(element) || element.contains(other.element)) return false
      if (element.labels && [...element.labels].includes(other.element)) return false
      if (small(other)) {
        const [ox, oy] = middle(other.box)
        if (Math.hypot(ox - x, oy - y) < 24) return true
      }
      const nx = Math.max(other.box.left, Math.min(x, other.box.right))
      const ny = Math.max(other.box.top, Math.min(y, other.box.bottom))
      return Math.hypot(nx - x, ny - y) < 12
    })
    if (!crowded) continue
    const name = (element.textContent || element.getAttribute('aria-label') || element.getAttribute('name') || element.tagName).replace(/\s+/g, ' ').trim()
    found.taps.push({ name: name.slice(0, 30), size: `${Math.round(box.width)}x${Math.round(box.height)}` })
  }
  return found
}

// ---- the walk ----

/** Down the page a screen at a time and back, so what appears on scroll has appeared and late pictures are asked for. */
async function scrollThrough(page) {
  await page.evaluate(async () => {
    const wait = (ms) => new Promise((done) => setTimeout(done, ms))
    for (let y = 0, n = 0; y < document.documentElement.scrollHeight && n < 100; y += innerHeight * 0.8, n += 1) {
      window.scrollTo({ top: y, behavior: 'instant' })
      await wait(80)
    }
    window.scrollTo({ top: 0, behavior: 'instant' })
  })
}

async function open(page, address) {
  const response = await page.goto(address, { waitUntil: 'load', timeout: 20000 })
  await page.waitForLoadState('networkidle', { timeout: 3000 }).catch(() => {})
  return response
}

const bare = (text) => text.toLowerCase().replace(/\s+/g, '').replace(/\d+/g, '#') // a counter may differ

/** One page at one size. Returns its faults as [kind, words], and the links it holds. */
async function look(browser, address, size, axe) {
  const faults = []
  const fault = (kind, words) => faults.push([kind, words])
  const viewport = { width: size.width, height: size.height }
  const context = await browser.newContext({ viewport, ...size.options })
  const page = await context.newPage()
  page.on('pageerror', (error) => fault('console', `console error: ${error.message}`))
  page.on('console', (message) => {
    // A file that did not load is told once, as a failed request.
    if (message.type() === 'error' && !message.text().startsWith('Failed to load resource')) fault('console', `console error: ${message.text()}`)
  })
  page.on('response', (response) => {
    if (response.status() >= 400) fault('request', `request failed (${response.status()}): ${short(response.url(), address)}`)
  })
  page.on('requestfailed', (request) => {
    const why = request.failure()?.errorText ?? ''
    if (!why.includes('ERR_ABORTED')) fault('request', `request failed (${why}): ${short(request.url(), address)}`)
  })
  await open(page, address)
  await scrollThrough(page)
  await page.waitForTimeout(400)
  const found = await page.evaluate(measureInPage, size.name === 'phone')
  const withScripts = await page.evaluate(textInPage)
  const unsure = []
  if (axe) {
    // Run through the browser's own channel, so the page's security policy need not allow it.
    await page.evaluate(axe.source)
    const result = await page.evaluate((tags) => window.axe.run(document, { runOnly: { type: 'tag', values: tags }, resultTypes: ['violations', 'incomplete'] }), WCAG)
    for (const rule of result.violations) {
      const where = rule.nodes.slice(0, 2).map((node) => node.target.join(' ')).join(' ; ')
      fault(`scan-${rule.id}`, `accessibility: ${rule.id}, ${rule.help} (${rule.nodes.length} place(s): ${where})`)
    }
    for (const rule of result.incomplete) unsure.push(`look yourself: ${rule.id} could not be decided in ${rule.nodes.length} place(s)`)
  }

  const plain = await browser.newContext({ viewport, ...size.options, javaScriptEnabled: false })
  const still = await plain.newPage()
  await open(still, address)
  await still.waitForTimeout(400)
  const without = bare((await still.evaluate(textInPage)).join(' '))
  // What the page's own HTML marks hidden is meant to wait for its script.
  const meant = bare(await still.evaluate(() => [...document.querySelectorAll('[hidden]')].map((e) => e.textContent).join(' ')))
  await plain.close()
  await context.close()

  for (const text of new Set(withScripts)) {
    if (bare(text).length >= 3 && !without.includes(bare(text)) && !meant.includes(bare(text))) fault('text', `text missing with scripts off: "${text.slice(0, 60)}"`)
  }
  if (found.wide > 1) fault('wide', `sideways scroll: the page is ${found.wide}px wider than the screen`)
  for (const src of found.pictures) fault('picture', `picture did not load: ${short(src, address)}`)
  for (const { size: px, text } of found.small) fault('small', `text ${px}px, under 12: "${text}"`)
  for (const tap of found.taps) fault('tap', `tap target ${tap.size}px, under 24: "${tap.name}"`)
  for (const anchor of found.anchors) fault('dead', `dead link: ${anchor} names nothing on the page`)
  return { faults, unsure, links: found.links }
}

/** An address of the site as its path; any other in full, without the part after ? where keys are carried. */
function short(address, page) {
  const url = new URL(address, page)
  if (url.protocol === 'data:') return 'a data: address'
  return url.origin === new URL(page).origin ? url.pathname : url.origin + url.pathname
}

/** The pictures the walk review asks for that a script can take. */
const picture = (name, part) => join(shots, `${name}-${part}.png`)
async function takePictures(browser, address, name) {
  for (const size of SIZES) {
    const context = await browser.newContext({ viewport: { width: size.width, height: size.height }, ...size.options })
    const page = await context.newPage()
    await page.goto(address, { waitUntil: 'commit', timeout: 20000 })
    await page.screenshot({ path: picture(name, `${size.name}-loading`) }).catch(() => {})
    await page.waitForLoadState('load', { timeout: 20000 }).catch(() => {})
    const tall = await page.evaluate(() => document.documentElement.scrollHeight)
    // A frame every fifth of a screen; a very long page in larger steps.
    const step = Math.max(size.height / 5, (tall - size.height) / 150)
    for (let y = 0, n = 0; ; y += step, n += 1) {
      const top = Math.max(0, Math.min(Math.round(y), tall - size.height))
      await page.evaluate((top) => window.scrollTo({ top, behavior: 'instant' }), top)
      await page.waitForTimeout(150)
      await page.screenshot({ path: picture(name, `${size.name}-${String(n).padStart(3, '0')}`) })
      if (top >= tall - size.height) break
    }
    await context.close()
  }
  for (const width of WIDTHS) {
    const context = await browser.newContext({ viewport: { width, height: 844 }, isMobile: width < 700, hasTouch: width < 1024 })
    const page = await context.newPage()
    await open(page, address)
    await scrollThrough(page)
    await page.screenshot({ path: picture(name, `width-${width}`), fullPage: true })
    await context.close()
  }
}

async function launch(chromium) {
  try {
    return await chromium.launch({ headless: true })
  } catch (error) {
    // No browser of Playwright's own: an installed Google Chrome will do.
    return await chromium.launch({ headless: true, channel: 'chrome' }).catch(() => { throw error })
  }
}

async function main() {
  const address = /^[a-z]+:\/\//i.test(from) ? new URL(from) : null
  if (address && !(/^https?:$/.test(address.protocol) && /^(localhost|127\.0\.0\.1|\[::1\]|.+\.localhost)$/.test(address.hostname))) {
    stop('Only a folder or a local address (localhost, 127.0.0.1, [::1] or a name ending in .localhost) is opened.')
  }
  const root = address ? null : resolve(from)
  if (root && !(await stat(root).catch(() => null))?.isDirectory()) stop(`There is no folder ${from}. ${USAGE}`)
  const paths = root ? await pagesIn(root) : [address.pathname + address.search]
  if (!paths.length) stop(`No .html page is in ${from}. Give the folder the build writes, or a local address.`)

  const playwright = borrowed('playwright', '@playwright/test', 'playwright-core')
  if (!playwright) {
    stop('Playwright is not in this project: `npm i -D playwright && npx playwright install chromium` adds it and its browser, and whether to is your choice.')
  }
  const browser = await launch(playwright.chromium)
  const server = root ? await serve(root) : null
  const axe = borrowed('axe-core')
  const lines = new Map() // page and words, to the sizes it was seen at
  const toLook = new Map() // the same, for what a person has to decide
  const note = (path, words, size, into = lines) => {
    const key = `${path}\n${words}`
    if (!into.has(key)) into.set(key, new Set())
    if (size) into.get(key).add(size)
  }
  let cut = 0
  try {
    const base = root ? `http://127.0.0.1:${server.address().port}` : address.origin
    if (shots) await mkdir(shots, { recursive: true })
    const asked = new Map()
    const reach = await browser.newContext()
    const listed = new Set(paths)
    // Three pages at a time.
    for (let done = 0; done < paths.length;) {
      const batch = paths.slice(done, done + 3) // the list may grow as links are found
      done += batch.length
      const walked = await Promise.all(batch.map(async (path) => {
        const full = base + path
        try {
          const seen = await Promise.all(SIZES.map((size) => look(browser, full, size, axe)))
          if (shots) await takePictures(browser, full, path.replace(/^\/|\/$|\.html$/g, '').replace(/[^\w.-]+/g, '-') || 'home')
          return { path, seen }
        } catch (error) {
          return { path, seen: [], error: error.message.split('\n')[0] }
        }
      }))
      for (const { path, seen, error } of walked) {
        if (error) note(path, `the page could not be looked at: ${error}`)
        seen.forEach(({ faults, unsure }, at) => {
          for (const words of unsure) note(path, words, SIZES[at].name, toLook)
          const kinds = new Map()
          for (const [words, kind] of new Map(faults.map(([k, w]) => [w, k]))) {
            if (!kinds.has(kind)) kinds.set(kind, [])
            kinds.get(kind).push(words)
          }
          for (const [kind, all] of kinds) {
            for (const words of all.slice(0, MOST_LINES)) note(path, words, SIZES[at].name)
            if (all.length > MOST_LINES) note(path, `and ${all.length - MOST_LINES} more of the kind "${kind}"`, SIZES[at].name)
          }
        })
        const links = seen.flatMap((s) => s.links)
        for (const link of new Set(links)) {
          const url = new URL(link)
          if (LEFT_ALONE.test(url.pathname + url.search)) continue
          if (!asked.has(link)) {
            asked.set(link, await reach.request.get(link, { timeout: 10000 }).then(
              (r) => ({ status: r.status(), page: (r.headers()['content-type'] ?? '').includes('text/html') }),
              () => ({ status: 'no answer', page: false })))
          }
          const got = asked.get(link)
          if (got.status === 'no answer' || got.status >= 400) note(path, `dead link: ${url.pathname} answers ${got.status}`)
          else if (address && got.page && !listed.has(url.pathname + url.search)) {
            // A local address is walked by its links.
            if (paths.length < MOST_PAGES) { listed.add(url.pathname + url.search); paths.push(url.pathname + url.search) } else cut += 1
          }
        }
      }
    }
  } finally {
    await browser.close()
    server?.close()
  }

  for (const [key, sizes] of [...lines, ...toLook]) {
    const [path, words] = key.split('\n')
    console.log(`${path} (${[...sizes].join(', ') || 'link'}): ${words}`)
  }
  if (!axe) console.log('The accessibility scan was not run: `npm i -D axe-core` adds axe-core to this project, and whether to is your choice.')
  const scope = `${paths.length} page(s) at a phone and a computer size`
  console.log(lines.size ? `${lines.size} fault(s) on ${scope}.` : `No fault found by these checks on ${scope}.`)
  if (cut) console.log(`Not looked at: links beyond the first ${MOST_PAGES} pages.`)
  console.log('Not seen by this script: how it looks, motion, a real phone, the keyboard, and what opens on a press.')
  if (shots) console.log(`Pictures: ${shots}`)
  process.exitCode = lines.size ? 1 : 0
}

await main().catch((error) => stop(`Could not look: ${error.message.split('\n')[0]}`))
