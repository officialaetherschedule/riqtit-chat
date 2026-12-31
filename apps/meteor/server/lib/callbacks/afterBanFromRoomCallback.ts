import type { IRoom, IUser } from '@riqtit/core-typings';

import { Callbacks } from './callbacksBase';

export const afterBanFromRoomCallback =
	Callbacks.create<(data: { bannedUser: IUser; userWhoBanned: IUser }, room: IRoom) => void>('afterBanFromRoom');
