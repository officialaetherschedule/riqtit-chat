import type { IMessage, IUser } from '@riqtit/core-typings';
import { Users } from '@riqtit/models';

export async function isMessageFromBot(message: IMessage): Promise<Pick<IUser, '_id' | 'roles'> | null> {
	return Users.isUserInRole(message.u._id, 'bot');
}
