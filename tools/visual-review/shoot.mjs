#!/usr/bin/env node
/**
 * Visual review screenshot runner (Desenvolve TO — DTO-UI-1).
 * Delegates to the repository's .venv Playwright Chromium runner (shoot.py)
 * so no extra node_modules installation is required.
 *
 * Usage:
 *   node tools/visual-review/shoot.mjs --out docs/evidence/ui-redesign/before
 */
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, '..', '..');
const venvPy = path.join(repoRoot, '.venv', 'bin', 'python');
const pyBin = existsSync(venvPy) ? venvPy : 'python3';
const pyScript = path.join(__dirname, 'shoot.py');

const res = spawnSync(pyBin, [pyScript, ...process.argv.slice(2)], {
  stdio: 'inherit',
  cwd: repoRoot,
});
process.exit(res.status ?? 1);
