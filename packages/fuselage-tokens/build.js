import { writeFile } from 'node:fs/promises';

import { kebabCase } from 'change-case';
import StyleDictionary from 'style-dictionary';
import { minifyDictionary } from 'style-dictionary/utils';

StyleDictionary.registerTransformGroup({
	name: 'json/riqtit',
	transforms: ['attribute/cti', 'name/pascal', 'color/hex'],
});

StyleDictionary.registerFormat({
	name: 'json/riqtit',
	async format({ dictionary }) {
		const tokens = dictionary.tokens[Object.keys(dictionary.tokens)[0]];
		return `${JSON.stringify(minifyDictionary(tokens, false), null, 2)}\n`;
	},
});

StyleDictionary.registerTransform({
	name: 'name/kebab/riqtit',
	type: 'name',
	transform: (token) => kebabCase(token.path.slice(1).join(' ')),
});

StyleDictionary.registerTransform({
	name: 'size/borderWidth/riqtit',
	type: 'value',
	filter: (token) => token.type === 'borderWidth',
	transform: (token) => {
		if (token.original.value === 0) return token.value;
		return `${token.value}px`;
	},
});

StyleDictionary.registerTransform({
	name: 'size/spacing/riqtit',
	type: 'value',
	filter: (token) => token.type === 'spacing',
	transform: (token) => `${token.value}px`,
});

StyleDictionary.registerTransform({
	name: 'fontFamily/css/riqtit',
	type: 'value',
	filter: (token) => token.attributes.type === 'fontFamily',
	transform: (token) => {
		if (Array.isArray(token.value)) {
			return `(${token.value.map((font) => (font.match(/\s/) ? `'${font}'` : font)).join(', ')})`;
		}

		return token.value;
	},
});

StyleDictionary.registerTransformGroup({
	name: 'scss/riqtit',
	transforms: [
		'attribute/cti',
		'name/kebab/riqtit',
		'time/seconds',
		'html/icon',
		'size/pxToRem',
		'size/borderWidth/riqtit',
		'size/spacing/riqtit',
		'color/css',
		'asset/url',
		'fontFamily/css/riqtit',
		'cubicBezier/css',
		'strokeStyle/css/shorthand',
		'border/css/shorthand',
		'typography/css/shorthand',
		'transition/css/shorthand',
		'shadow/css/shorthand',
	],
});

StyleDictionary.registerFormat({
	name: 'dts/riqtit',
	async format({ dictionary }) {
		const moduleName = Object.keys(dictionary.tokens)[0];
		const tokens = minifyDictionary(dictionary.tokens[moduleName], false);

		return `declare const ${moduleName}: ${JSON.stringify(tokens, null, 2)};\nexport = ${moduleName};`;
	},
});

console.log('Build started...');
console.log('\n==============================================');

// APPLY THE CONFIGURATION
// needs to be done _before_ applying the configuration
const StyleDictionaryExtended = new StyleDictionary('./config.js', {
	verbosity: 'verbose',
});

await StyleDictionaryExtended.hasInitialized;

// Build all platforms
await StyleDictionaryExtended.buildAllPlatforms();

// The declarations describe JSON modules, which are CommonJS to every module resolution mode.
await writeFile('dist/package.json', `${JSON.stringify({ type: 'commonjs' }, null, '\t')}\n`);

console.log('\n==============================================');
console.log('\nBuild completed!');
