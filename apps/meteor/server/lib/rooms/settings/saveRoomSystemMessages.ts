import { ClientSafeError } from '@riqtit/core-services';
import type { MessageTypesValues } from '@riqtit/core-typings';
import { Rooms } from '@riqtit/models';

import { MessageTypesValues as messageTypesValues } from '../../../../lib/MessageTypes';

export const saveRoomSystemMessages = async function (rid: string, systemMessages: MessageTypesValues[]) {
	if (systemMessages?.some((value) => !messageTypesValues.map(({ key }) => key).includes(value))) {
		throw new ClientSafeError('invalid-room', 'Invalid option', {
			function: 'Riqtit.saveRoomSystemMessages',
		});
	}
	return Rooms.setSystemMessagesById(rid, systemMessages);
};
