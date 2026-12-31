import type { IDeviceManagementService } from '@riqtit/core-services';
import { ServiceClassInternal } from '@riqtit/core-services';
import { getHeader } from '@riqtit/tools';

import { deviceManagementEvents } from './events';

export class DeviceManagementService extends ServiceClassInternal implements IDeviceManagementService {
	protected name = 'device-management';

	constructor() {
		super();

		this.onEvent('accounts.login', async ({ userId, connection }) => {
			if (!connection.loginToken) {
				deviceManagementEvents.emit('device-login', {
					userId,
					userAgent: getHeader(connection.httpHeaders, 'user-agent'),
					clientAddress: connection.clientAddress || getHeader(connection.httpHeaders, 'x-real-ip'),
				});
			}
		});
	}
}
