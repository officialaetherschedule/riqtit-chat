import type { ClassificationBannerPayload, IRoom } from '@riqtit/core-typings';
import { makeFunction } from '@riqtit/patch-injection';

export const getRoomClassificationBanner = makeFunction(
	async (_room: Pick<IRoom, 't' | 'abacAttributes' | 'federated' | 'prid' | 'teamId'>): Promise<ClassificationBannerPayload | undefined> =>
		undefined,
);
