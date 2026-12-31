import { generateStampedLoginToken, hashStampedToken } from '@riqtit/account-utils';
import type { StampedLoginToken } from '@riqtit/account-utils';
import type { IUser } from '@riqtit/core-typings';
import { Users } from '@riqtit/models';

export async function issueLoginToken(userId: IUser['_id']): Promise<StampedLoginToken> {
	const stampedToken = generateStampedLoginToken();
	await Users.addLoginToken(userId, hashStampedToken(stampedToken));

	return stampedToken;
}
