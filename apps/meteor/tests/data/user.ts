import type { Credentials } from '@riqtit/api-client';
import type { IUser } from '@riqtit/core-typings';

export const password = 'R0ck3t.ch@tP@ssw0rd1234.!';
export const adminUsername = 'riqtit.internal.admin.test';
export const adminEmail = `${adminUsername}@riqtit`;
export const adminPassword = adminUsername;

export type IUserWithCredentials = {
	user: IUser;
	credentials: Credentials;
};
