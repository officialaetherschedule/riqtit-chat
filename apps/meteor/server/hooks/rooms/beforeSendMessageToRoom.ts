import type { IRoom } from '@riqtit/core-typings';
import { makeFunction } from '@riqtit/patch-injection';

export const beforeSendMessageToRoom = makeFunction(async (_room: IRoom) => {
	// no op on CE
});
