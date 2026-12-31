import type { IRole } from '@riqtit/core-typings';

import { createMappedCodec } from './mappedData';

/**
 * Riqtit `IRole` <-> Apps-Engine role.
 *
 * A pure field-rename with an `_unmappedProperties_` bucket, so it is expressed directly via
 * {@link createMappedCodec}. Keys are the Apps-Engine names, values the Riqtit names (checked
 * against `keyof IRole`).
 */
export const RoleCodec = createMappedCodec<IRole>({
	id: '_id',
	name: 'name',
	description: 'description',
	mandatory2fa: 'mandatory2fa',
	protected: 'protected',
	scope: 'scope',
});
