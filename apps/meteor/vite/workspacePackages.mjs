// Workspace packages the standalone client still reads from their built dist: their build does more than compile
// TypeScript (typia transforms, a generated grammar or resources, their own bundlers).
export const distOnlyWorkspacePackages = [
	'@riqtit/apps',
	'@riqtit/apps-engine',
	'@riqtit/core-typings',
	'@riqtit/fuselage-tokens',
	'@riqtit/i18n',
	'@riqtit/message-parser',
	'@riqtit/ui-kit',
];

// Built only for the files public/ links to (the audio recording worker, the voice call popout page).
export const publicAssetWorkspacePackages = ['@riqtit/mp3-encoder', '@riqtit/ui-voip'];
