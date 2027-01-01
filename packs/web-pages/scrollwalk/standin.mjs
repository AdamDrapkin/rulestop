// Part of Rulestop. Licence: see LICENSE in the repository's top folder.
// A stand-in for a program of the scroll walk, for the tests only. It looks at nothing: it gives the made-up result
// that standin.json in the site folder holds under its own file name.
import { readFileSync } from 'node:fs'
import { basename, join } from 'node:path'

const made = JSON.parse(readFileSync(join(process.argv[2], 'standin.json'), 'utf8'))[basename(process.argv[1], '.mjs')]
if (made.report) process.stdout.write(JSON.stringify(made.report))
process.exitCode = made.exit
