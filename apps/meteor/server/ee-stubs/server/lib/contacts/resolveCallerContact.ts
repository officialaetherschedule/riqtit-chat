// Riqtit CE: no-op stub replacing Rocket.Chat EE module "ee/server/lib/contacts/resolveCallerContact"
import type { IContact, IUser } from '@rocket.chat/core-typings';

export async function resolveCallerContact(
	_uid: IUser['_id'],
	_extension: string,
): Promise<Pick<IContact, '_id' | 'displayName'> | undefined> {
	return undefined;
}
