#!/usr/bin/env node
// Riqtit CI: every .json file in the repo must be parseable JSON.
// Skips editor/devcontainer/tsconfig files, which commonly use JSONC comments.
import { readdirSync, readFileSync } from 'node:fs';
import { join, relative } from 'node:path';

const SKIP_DIRS = new Set(['.git', 'node_modules', '.yarn', '.vscode']);
// Applied to the repo-relative path; matches known JSONC-style files
// (comments / trailing commas are valid for these toolchains but not strict JSON)
const SKIP_PATHS = [
	/(^|\/)tsconfig[^/]*\.json$/,
	/(^|\/)jsconfig[^/]*\.json$/,
	/\/tsconfig\//, // shared tsconfig base files (base.json, client.json, server.json)
	/(^|\/)devcontainer\.json$/,
	/\.jsonc$/,
	/(^|\/)example-app\.json$/, // apps-engine example definition, intentionally JSONC
];

const files = [];
(function walk(dir) {
	for (const e of readdirSync(dir, { withFileTypes: true })) {
		if (e.isDirectory()) {
			if (!SKIP_DIRS.has(e.name)) walk(join(dir, e.name));
			continue;
		}
		if (!e.name.endsWith('.json')) continue;
		files.push(join(dir, e.name));
	}
})('.');

let bad = 0;
for (const f of files) {
	const rel = relative('.', f);
	if (SKIP_PATHS.some((re) => re.test(rel))) continue;
	try {
		JSON.parse(readFileSync(f, 'utf8'));
	} catch (err) {
		bad++;
		console.error(`INVALID ${rel}: ${err.message}`);
	}
}
console.log(`checked ${files.length} JSON files, ${bad} invalid`);
process.exit(bad ? 1 : 0);
