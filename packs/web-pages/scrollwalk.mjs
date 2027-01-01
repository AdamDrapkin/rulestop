// Checks a built web page that moves with the scroll. OPTIONAL. Runs the programs in scrollwalk/ one after another.
// Usage: node scrollwalk.mjs <folder of built pages | http://localhost...> [--out DIR] [--json]
// Ends 0 when every program looked and found nothing, 1 when one found something, 2 when NOT CHECKED.
import { execFile } from 'node:child_process'
import { existsSync, mkdirSync, mkdtempSync, statSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const USAGE = 'usage: node scrollwalk.mjs <folder of built pages | http://localhost...> [--out DIR] [--json]'
const PROGRAMS = ['steps', 'flick', 'bar', 'bands', 'film']
const MOST_MS = 420000
const HERE = join(dirname(fileURLToPath(import.meta.url)), 'scrollwalk')

const args = process.argv.slice(2)
let asJson = false
let out = null
let site = null
for (let i = 0; i < args.length; i++) {
  if (args[i] === '--json') asJson = true
  else if (args[i] === '--out') out = args[++i]
  else if (!site) site = args[i]
}

const report = { checked: false, pages: [], findings: [], pictures: [], programs: {} }

/** Prints the result and ends. */
function finish(not) {
  report.checked = not.length === 0
  if (not.length) report.why = `NOT CHECKED: ${not.join('; ')}`
  if (out) {
    try { writeFileSync(join(out, 'report.json'), JSON.stringify(report, null, 2)) } catch (error) { process.stderr.write(`report.json not written: ${error.code}\n`) }
  }
  let said = ''
  if (asJson) said = JSON.stringify(report, null, 2) + '\n'
  else {
    for (const f of report.findings) said += `${f.kind} ${f.page} (${f.browser} ${f.width}) at ${f.where || '(page)'}: ${f.words} [${f.picture}]\n`
    for (const p of report.pictures) said += `to look at: ${p}\n`
    if (not.length) said += `${report.why}\n`
    if (report.findings.length) said += `${report.findings.length} finding(s).\n`
    else if (!not.length) said += 'Nothing found by these checks.\n'
    if (out) said += `Pictures and report.json: ${out}\n`
  }
  if (not.length && asJson) process.stderr.write(report.why + '\n')
  process.stdout.write(said, () => process.exit(report.findings.length ? 1 : not.length ? 2 : 0))
}

function local(address) {
  try {
    const u = new URL(address)
    return /^https?:$/.test(u.protocol) && !u.username && !u.password && ['localhost', '127.0.0.1', '[::1]'].includes(u.hostname)
  } catch {
    return false
  }
}

/** One program's answer: {code, told}. */
function run(name, folder) {
  return new Promise((done) => {
    execFile(process.execPath, [join(HERE, `${name}.mjs`), site, '--out', folder, '--json'],
      { timeout: MOST_MS, killSignal: 'SIGKILL', maxBuffer: 16 << 20 }, (error, stdout, stderr) => {
        process.stderr.write(stderr)
        let told = null
        try { told = JSON.parse(stdout) } catch {}
        done({ code: error ? error.code : 0, told })
      })
  })
}

/** Why this answer cannot be taken as a look, or ''. A finding is kept even then. */
function doubt({ code, told }) {
  if (!told || !Array.isArray(told.findings)) return 'gave no readable result'
  if (code === 2 || told.checked !== true) return String(told.why || 'did not look').replace(/^NOT CHECKED: /, '')
  if (code !== (told.findings.length ? 1 : 0)) return 'ended in a way its result does not fit'
  return ''
}

async function main() {
  if (!site) return finish([USAGE])
  if (/^[a-z][a-z0-9+.-]+:\/\//i.test(site)) {
    if (!local(site)) return finish(['only a folder or an address on this computer (http://localhost...) is looked at'])
  } else {
    if (!existsSync(site) || !statSync(site).isDirectory()) return finish([`${site} is not a folder`])
    site = resolve(site)
  }
  out = resolve(out || mkdtempSync(join(tmpdir(), 'scrollwalk-')))
  mkdirSync(out, { recursive: true })
  const not = []
  const missing = PROGRAMS.filter((name) => !existsSync(join(HERE, `${name}.mjs`)))
  if (missing.length) not.push(`not in this version: ${missing.join(', ')}`)
  for (const name of PROGRAMS.filter((n) => !missing.includes(n))) {
    const folder = join(out, name)
    mkdirSync(folder, { recursive: true })
    const answer = await run(name, folder)
    const why = doubt(answer)
    report.programs[name] = why ? 'not checked' : 'looked'
    if (why) not.push(`${name}: ${why}`)
    for (const f of answer.told?.findings ?? []) report.findings.push({ ...f, picture: f.picture ? `${name}/${f.picture}` : '' })
    for (const p of answer.told?.pictures ?? []) report.pictures.push(`${name}/${p}`)
    for (const page of answer.told?.pages ?? []) if (!report.pages.includes(page)) report.pages.push(page)
  }
  finish(not)
}

main().catch((error) => finish([`it could not run: ${error.message}`]))
