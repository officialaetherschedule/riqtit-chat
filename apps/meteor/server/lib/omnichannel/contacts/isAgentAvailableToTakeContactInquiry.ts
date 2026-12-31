import type { ILivechatContact, ILivechatVisitor, IOmnichannelSource } from '@riqtit/core-typings';
import { makeFunction } from '@riqtit/patch-injection';

export const isAgentAvailableToTakeContactInquiry = makeFunction(
	async (
		_visitorId: ILivechatVisitor['_id'],
		_source: IOmnichannelSource,
		_contactId: ILivechatContact['_id'],
	): Promise<{ error: string; value: false } | { value: true }> => ({
		value: true,
	}),
);
