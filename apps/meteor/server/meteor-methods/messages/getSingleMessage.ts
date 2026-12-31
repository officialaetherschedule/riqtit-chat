import { ClientSafeError } from '@riqtit/core-services';
import type { IMessage } from '@riqtit/core-typings';
import { Messages } from '@riqtit/models';

import { canAccessRoomIdAsync } from '../../lib/authorization/canAccessRoom';

export const getSingleMessage = async (userId: string, mid: IMessage['_id']): Promise<IMessage | null> => {
	const msg = await Messages.findOneById(mid);

	if (!msg?.rid) {
		return null;
	}

	if (!(await canAccessRoomIdAsync(msg.rid, userId))) {
		throw new ClientSafeError('error-not-allowed', 'Not allowed', { method: 'getSingleMessage' });
	}

	return msg;
};
