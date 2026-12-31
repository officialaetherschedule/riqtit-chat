import type { IOutboundMessageProviderService } from '@riqtit/core-typings';
import { makeFunction } from '@riqtit/patch-injection';

export const getOutboundService = makeFunction((): IOutboundMessageProviderService => {
	throw new Error('error-no-license');
});
