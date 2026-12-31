import { hashPassword } from '@riqtit/account-utils';
import type { IUser } from '@riqtit/core-typings';
import type { Updater } from '@riqtit/model-typings';

export async function setPasswordUpdater(
	updater: Updater<IUser>,
	newPlaintextPassword: string,
	options: { logout?: boolean } = { logout: true },
) {
	updater.set('services.password.bcrypt', await hashPassword(newPlaintextPassword));

	if (options.logout) {
		updater.unset('services.resume.loginTokens');
	}
}
