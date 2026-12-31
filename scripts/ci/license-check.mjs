#!/usr/bin/env node
// Riqtit CI: the MIT license requires keeping the original copyright notice.
// This guards against accidentally stripping Rocket.Chat's attribution.
import { readFileSync } from 'node:fs';

let fail = 0;
const text = readFileSync('LICENSE', 'utf8');
for (const required of [
	'MIT (Expat)',
	'Rocket.Chat Technologies Corp',
	'Permission is hereby granted',
]) {
	if (!text.includes(required)) {
		fail = 1;
		console.error(`LICENSE is missing required attribution text: "${required}"`);
	}
}
console.log(fail ? 'license check FAILED' : 'license check OK');
process.exit(fail);
