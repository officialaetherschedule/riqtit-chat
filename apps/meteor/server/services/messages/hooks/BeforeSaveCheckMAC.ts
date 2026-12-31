import { ClientSafeError, Omnichannel } from '@riqtit/core-services';
import { isOmnichannelRoom } from '@riqtit/core-typings';
import type { IRoom, IMessage } from '@riqtit/core-typings';

export class BeforeSaveCheckMAC {
	async isWithinLimits({ message, room }: { message: IMessage; room: IRoom }): Promise<void> {
		if (!isOmnichannelRoom(room)) {
			return;
		}

		if (message.token) {
			return;
		}

		if (message.t) {
			return;
		}

		const canSendMessage = await Omnichannel.isWithinMACLimit(room);
		if (!canSendMessage) {
			throw new ClientSafeError('error-mac-limit-reached');
		}
	}
}
