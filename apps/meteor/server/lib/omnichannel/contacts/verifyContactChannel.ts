import type { ILivechatContact } from '@riqtit/core-typings';
import { makeFunction } from '@riqtit/patch-injection';

export type VerifyContactChannelParams = {
	contactId: string;
	field: string;
	value: string;
	visitorId: string;
	roomId: string;
};

export const verifyContactChannel = makeFunction(async (_params: VerifyContactChannelParams): Promise<ILivechatContact | null> => null);
