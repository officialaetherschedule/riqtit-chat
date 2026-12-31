#!/usr/bin/env node
// Riqtit CI: enforces that the repository tree is fully Riqtit-branded.
//
// The whole tree must be free of upstream "Rocket.Chat" spellings, except for
// the legally required attribution kept in exactly three places:
//   - LICENSE                 (MIT copyright notice — must be preserved)
//   - CREDITS.md              (upstream attribution)
//   - README.md               (only inside its "## Acknowledgements" section)
//
// The Unicode rocket emoji name (`:rocket:` / 🚀) is not branding and is
// allowed in a small allowlist of emoji data/story files.
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { join } from 'node:path';

let fail = 0;
const bail = (m) => {
	fail = 1;
	console.error(`BRAND: ${m}`);
};

// ---------------------------------------------------------------- allowlists
const ATTRIBUTION_FILES = new Set(['LICENSE', 'CREDITS.md']);
const README_ATTRIBUTION_SECTION = '## Acknowledgements';

// Files where the word "rocket" is the Unicode rocket emoji (U+1F680), not
// upstream branding. No "Rocket.Chat"-style spelling is allowed even here.
const EMOJI_NAME_ALLOWLIST = [
	'packages/livechat/src/lib/emoji/emojis.ts',
	'packages/message-parser/benchmarks/parser.bench.ts',
	'packages/fuselage/src/components/Message/MessageReactions/MessageReactions.stories.tsx',
	'packages/fuselage/src/components/Message/Messages.stories.tsx',
];

// Any spelling of the upstream brand, e.g. Rocket.Chat, RocketChat,
// rocket.chat, rocketchat, Rocket_Chat, ROCKET.CHAT, "Rocket Chat"...
const BRAND_RE = /rocket[ ._]?chat/i;

// Whole-word "rocket" occurrences outside emoji contexts (slip-throughs like
// leftover identifiers) are flagged only when not in the emoji allowlist.
const ROCKET_WORD_RE = /rocket/i;

const SKIP_DIRS = new Set(['.git', 'node_modules', '.yarn']);

function listFiles() {
	const out = execFileSync('git', ['ls-files'], { encoding: 'utf8' });
	return out.split('\n').filter(Boolean);
}

function scan() {
	let checked = 0;
	for (const file of listFiles()) {
		const top = file.split('/')[0];
		if (SKIP_DIRS.has(top)) continue;
		if (file === 'scripts/ci/brand-check.mjs') continue; // this checker contains the patterns it searches for
		if (file === 'scripts/ci/license-check.mjs') continue; // asserts the LICENSE attribution text

		if (file === 'README.md') {
			checkReadme();
			continue;
		}
		if (ATTRIBUTION_FILES.has(file)) {
			checkAttribution(file);
			continue;
		}

		let text;
		try {
			if (statSync(file).isDirectory?.()) continue;
			text = readFileSync(file, 'utf8');
		} catch {
			continue; // binary or unreadable
		}

		checked++;

		if (BRAND_RE.test(text)) {
			bail(`${file}: contains upstream branding (rocket...chat spelling)`);
			continue;
		}

		if (ROCKET_WORD_RE.test(text) && !EMOJI_NAME_ALLOWLIST.includes(file)) {
			bail(`${file}: contains the word "rocket" — rename or add to the emoji allowlist if this is the 🚀 emoji`);
		}
	}
	console.log(`branding scan: ${checked} files checked`);
}

function checkAttribution(file) {
	const text = readFileSync(file, 'utf8');
	if (!/Rocket\.Chat/.test(text)) {
		bail(`${file}: expected upstream attribution text (MIT requirement) is missing`);
	}
}

function checkReadme() {
	const readme = readFileSync('README.md', 'utf8');
	const idx = readme.indexOf(README_ATTRIBUTION_SECTION);
	if (idx === -1) {
		bail(`README.md is missing the required "${README_ATTRIBUTION_SECTION}" section`);
		return;
	}
	if (BRAND_RE.test(readme.slice(0, idx))) {
		bail('README.md mentions the upstream brand outside the Acknowledgements section');
	}
	if (!/Rocket\.Chat/.test(readme.slice(idx))) {
		bail('Acknowledgements section must credit the upstream project (attribution required)');
	}
	if ((readme.match(/Riqtit/g) || []).length < 5) {
		bail('README.md should present Riqtit prominently (fewer than 5 mentions)');
	}
}

scan();

const pkg = JSON.parse(readFileSync('package.json', 'utf8'));
if (pkg.name !== 'riqtit') {
	bail(`package.json "name" should be "riqtit", got "${pkg.name}"`);
}

console.log(fail ? 'branding check FAILED' : 'branding check OK');
process.exit(fail);
