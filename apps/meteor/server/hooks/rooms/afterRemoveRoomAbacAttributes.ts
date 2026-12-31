import type { IRoom, IUser } from '@riqtit/core-typings';
import { makeFunction } from '@riqtit/patch-injection';

export const afterRemoveRoomAbacAttributes = makeFunction(
	async (_room: Pick<IRoom, '_id' | 'name' | 'abacAttributes'>, _actor: Pick<IUser, '_id' | 'username' | 'name'>) => {
		// no op on CE
	},
);
