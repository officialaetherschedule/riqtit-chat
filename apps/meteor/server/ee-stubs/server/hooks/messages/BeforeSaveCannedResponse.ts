// Riqtit CE: no-op stub replacing Rocket.Chat EE module "ee/server/hooks/messages/BeforeSaveCannedResponse"
import type { IMessage, IRoom, IUser } from '@rocket.chat/core-typings';

export class BeforeSaveCannedResponse {
	public async replacePlaceholders({
		message,
	}: {
		message: IMessage;
		room: IRoom;
		user: Pick<IUser, '_id' | 'username' | 'name' | 'emails' | 'language'>;
	}): Promise<IMessage> {
		return message;
	}
}
