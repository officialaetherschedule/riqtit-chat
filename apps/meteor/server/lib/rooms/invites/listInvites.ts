import { ClientSafeError } from '@riqtit/core-services';
import { Invites } from '@riqtit/models';

import { hasPermissionAsync } from '../../authorization/hasPermission';

export const listInvites = async (userId: string) => {
	if (!userId) {
		throw new ClientSafeError('error-unauthenticated', 'Unauthenticated', { method: 'listInvites' });
	}

	if (!(await hasPermissionAsync(userId, 'create-invite-links'))) {
		throw new ClientSafeError('not_authorized');
	}

	return Invites.find({}).toArray();
};
