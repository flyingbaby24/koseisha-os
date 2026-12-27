// PROPOSED TOOL — run only at formal integration, after Owner approval.
//   node site-redesign/entrance-2/integration/make-manifest.mjs <production build dir> <approver> > docs/entrance.manifest.json
// Lists every file of the production build with its SHA-256. The approver and date record who accepted this exact set.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
const [dir, approver = ''] = process.argv.slice(2);
if (!dir) throw Error('usage: make-manifest.mjs <production build dir> <approver>');
const sha256 = {};
const walk = d => { for (const e of fs.readdirSync(d, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) { const f = path.join(d, e.name); if (e.isDirectory()) walk(f); else sha256[path.relative(dir, f).split(path.sep).join('/')] = crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex'); } };
walk(dir);
process.stdout.write(JSON.stringify({ owner: 'site-redesign/entrance-2', approvedBy: approver, approvedAt: new Date().toISOString().slice(0, 10), sha256 }, null, 1) + '\n');
