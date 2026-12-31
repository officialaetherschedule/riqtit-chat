import type { IOutgoingIntegration } from '@riqtit/core-typings';
import { Integrations } from '@riqtit/models';

import { triggerHandler } from './lib/triggerHandler';

export const loadOutgoingIntegrations = async (): Promise<void> => {
	await Integrations.find<IOutgoingIntegration>({ type: 'webhook-outgoing' }).forEach((data) =>
		triggerHandler.addIntegration(data as IOutgoingIntegration),
	);
};
