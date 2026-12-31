import type { IPushToken, RegisterPushTokenInput } from '@riqtit/core-typings';

import type { IServiceClass } from './ServiceClass';

export interface IPushService extends IServiceClass {
	registerPushToken(data: RegisterPushTokenInput): Promise<Omit<IPushToken, 'authToken'>>;
}
