import { existsSync } from 'node:fs'
import { spawn } from 'node:child_process'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const webRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const projectRoot = resolve(webRoot, '..')
const args = process.argv.slice(2)
const externalAPI = process.env.GROUPREPORT_API
const api = externalAPI || 'http://127.0.0.1:8765'
const children = []

function start(command, commandArgs, options) {
  const child = spawn(command, commandArgs, { stdio: 'inherit', ...options })
  children.push(child)
  child.on('error', error => {
    console.error(error.message)
    shutdown(1)
  })
  return child
}

if (!externalAPI) {
  const bundledPython = process.platform === 'win32'
    ? resolve(projectRoot, '.venv', 'Scripts', 'python.exe')
    : resolve(projectRoot, '.venv', 'bin', 'python')
  const python = process.env.GROUPREPORT_PYTHON || (existsSync(bundledPython) ? bundledPython : 'python')
  const backend = start(python, ['-m', 'app.main', '--port', '8765', '--no-browser'], {
    cwd: projectRoot,
    env: { ...process.env, GROUPREPORT_DATA_DIR: process.env.GROUPREPORT_DATA_DIR || resolve(projectRoot, 'data') },
  })
  backend.on('exit', code => { if (code && !closing) shutdown(code) })
}

const vite = start(process.execPath, [resolve(webRoot, 'node_modules', 'vite', 'bin', 'vite.js'), ...args], {
  cwd: webRoot,
  env: { ...process.env, GROUPREPORT_API: api },
})
vite.on('exit', code => shutdown(code ?? 0))

let closing = false
function shutdown(code = 0) {
  if (closing) return
  closing = true
  for (const child of children) {
    if (!child.killed) child.kill()
  }
  process.exitCode = code
}
process.on('SIGINT', () => shutdown(0))
process.on('SIGTERM', () => shutdown(0))
process.on('exit', () => {
  for (const child of children) {
    if (!child.killed) child.kill()
  }
})
