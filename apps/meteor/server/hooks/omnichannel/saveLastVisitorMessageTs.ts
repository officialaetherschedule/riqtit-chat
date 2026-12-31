import { isMessageFromVisitor } from '@riqtit/core-typings';
import { LivechatRooms } from '@riqtit/models';

import { callbacks } from '../../lib/callbacks';

callbacks.add(
	'afterOmnichannelSaveMessage',
	async (message, { roomUpdater }) => {
		if (message.t || !isMessageFromVisitor(message)) {
			return message;
		}

		LivechatRooms.getVisitorLastMessageTsUpdateQueryByRoomId(message.ts, roomUpdater);

		return message;
	},
	callbacks.priority.HIGH,
	'save-last-visitor-message-timestamp',
);
