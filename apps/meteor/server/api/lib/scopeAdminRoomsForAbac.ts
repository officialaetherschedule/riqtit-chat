import type { IRoom, IRoomAbacRedaction, RoomAdminFieldsType } from '@riqtit/core-typings';
import { makeFunction } from '@riqtit/patch-injection';

export const scopeAdminRoomsForAbac = makeFunction(
	async (rooms: Pick<IRoom, RoomAdminFieldsType>[], _uid: string): Promise<Array<Pick<IRoom, RoomAdminFieldsType> & IRoomAbacRedaction>> =>
		rooms,
);
