import type { IRoom, IUser } from '@riqtit/core-typings';
import { makeFunction } from '@riqtit/patch-injection';

export type FilterDefaultChannelsOptions = { refreshUserAttributes?: boolean; audit?: boolean };

export const filterDefaultChannelsForUser = makeFunction(
	async (rooms: IRoom[], _user: IUser, _options?: FilterDefaultChannelsOptions): Promise<IRoom[]> => rooms,
);
