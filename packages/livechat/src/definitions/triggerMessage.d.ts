import type { IOmnichannelAgent } from '@riqtit/core-typings';

export type TriggerMessage = {
	msg?: string;
	token: string;
	u: Serialized<IOmnichannelAgent>;
	ts: string;
	_id: string;
	trigger: boolean;
};
