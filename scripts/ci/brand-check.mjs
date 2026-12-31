#!/usr/bin/env node
// Riqtit CI: verifies the rebrand and the required Rocket.Chat attribution.
// - README.md must be fully Riqtit-branded; "Rocket.Chat" may appear ONLY in
//   its "## Acknowledgements" section (MIT attribution requirement).
// - package.json must be named "riqtit".
// - CREDITS.md must credit Rocket.Chat.
import { readFileSync } from 'node:fs';

let fail = 0;
const bail = (m) => {
	fail = 1;
	console.error(`BRAND: ${m}`);
};

const readme = readFileSync('README.md', 'utf8');
const marker = '## Acknowledgements';
const idx = readme.indexOf(marker);
if (idx === -1) {
	bail(`README.md is missing the required "${marker}" section`);
} else {
	if (readme.slice(0, idx).includes('Rocket.Chat')) {
		bail('README.md mentions "Rocket.Chat" outside the Acknowledgements section');
	}
	if (!readme.slice(idx).includes('Rocket.Chat')) {
		bail('Acknowledgements section must credit Rocket.Chat (attribution required)');
	}
}
if ((readme.match(/Riqtit/g) || []).length < 5) {
	bail('README.md should present Riqtit prominently (fewer than 5 mentions)');
}

const pkg = JSON.parse(readFileSync('package.json', 'utf8'));
if (pkg.name !== 'riqtit') {
	bail(`package.json "name" should be "riqtit", got "${pkg.name}"`);
}

try {
	if (!readFileSync('CREDITS.md', 'utf8').includes('Rocket.Chat')) {
		bail('CREDITS.md must credit Rocket.Chat');
	}
} catch {
	bail('CREDITS.md is missing');
}

console.log(fail ? 'branding check FAILED' : 'branding check OK');
process.exit(fail);
