import { ClientSafeError } from '@riqtit/core-services';
import { Rooms, Subscriptions } from '@riqtit/models';
import { isRecord } from '@riqtit/tools';
import type { UpdateResult } from 'mongodb';

import { notifyOnSubscriptionChangedByRoomId } from '../../notifyListener';

export const saveRoomCustomFields = async function (rid: string, roomCustomFields: Record<string, any>): Promise<UpdateResult> {
	if (!isRecord(roomCustomFields)) {
		throw new ClientSafeError('invalid-roomCustomFields-type', 'Invalid roomCustomFields type', {
			function: 'Riqtit.saveRoomCustomFields',
		});
	}

	const ret = await Rooms.setCustomFieldsById(rid, roomCustomFields);

	// Update customFields of any user's Subscription related with this rid
	const { modifiedCount } = await Subscriptions.updateCustomFieldsByRoomId(rid, roomCustomFields);
	if (modifiedCount) {
		void notifyOnSubscriptionChangedByRoomId(rid);
	}

	return ret;
};
