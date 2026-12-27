// PROPOSED FILE — destination: docs/tools/entrance-guard.mjs. Not installed; see docs/CODEX-HANDOVER.md.
//
// The Entrance, Directory and Project Map are owned by site-redesign/entrance-2 and listed, with their SHA-256,
// in docs/entrance.manifest.json. No other generator may write them. This guard fails loudly when one has changed.
//   node docs/tools/entrance-guard.mjs            check; exit 1 on any difference
//   import { assertEntranceIntact } from './entrance-guard.mjs'   same check from another script
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';

const docs = fileURLToPath(new URL('../', import.meta.url));
export function entranceProblems(root = docs) {
  const file = path.join(root, 'entrance.manifest.json');
  if (!fs.existsSync(file)) return ['entrance.manifest.json is missing'];
  const manifest = JSON.parse(fs.readFileSync(file, 'utf8')), problems = [];
  for (const [rel, expected] of Object.entries(manifest.sha256)) {
    const f = path.join(root, rel);
    if (!fs.existsSync(f)) { problems.push(`${rel}: missing`); continue; }
    const actual = crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
    if (actual !== expected) problems.push(`${rel}: changed`);
  }
  return problems;
}
// Paths (relative to docs/) that only site-redesign/entrance-2 may write.
export function entranceFiles(root = docs) {
  const file = path.join(root, 'entrance.manifest.json');
  return new Set(fs.existsSync(file) ? Object.keys(JSON.parse(fs.readFileSync(file, 'utf8')).sha256) : []);
}
export function assertEntranceIntact(root = docs) {
  const problems = entranceProblems(root);
  if (problems.length) throw new Error(`Protected entrance files differ from docs/entrance.manifest.json:\n  ${problems.join('\n  ')}\nThese pages change only through site-redesign/entrance-2 with Owner approval.`);
}
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const problems = entranceProblems();
  if (problems.length) { console.error(problems.join('\n')); process.exit(1); }
  console.log('entrance files intact');
}
