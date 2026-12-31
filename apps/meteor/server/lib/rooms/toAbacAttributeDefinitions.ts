import type { IAbacAttributeDefinition } from '@riqtit/core-typings';

export const toAbacAttributeDefinitions = (attributes?: Record<string, string[]>): IAbacAttributeDefinition[] | undefined =>
	attributes && Object.entries(attributes).map(([key, values]) => ({ key, values }));
