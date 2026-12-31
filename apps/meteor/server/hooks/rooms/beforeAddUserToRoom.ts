import type { IRoom, IUser } from '@riqtit/core-typings';
import { makeFunction } from '@riqtit/patch-injection';

export const beforeAddUserToRoom = makeFunction(async (_users: IUser['username'][], _room: IRoom, _actor?: IUser) => {
	// no op on CE
});
