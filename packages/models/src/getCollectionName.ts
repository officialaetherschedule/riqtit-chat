const prefix = 'riqtit_';
export function getCollectionName(name: string): string {
	return `${prefix}${name}`;
}
