import { ClientSafeError } from '@riqtit/core-services';
import type { IUser } from '@riqtit/core-typings';
import type { Updater } from '@riqtit/model-typings';

import type { SaveUserData } from './saveUser';

const MAX_NICKNAME_LENGTH = 120;

export const handleNickname = (userUpdater: Updater<IUser>, nickname: SaveUserData['nickname']) => {
	if (nickname?.trim()) {
		if (nickname.length > MAX_NICKNAME_LENGTH) {
			throw new ClientSafeError('error-nickname-size-exceeded', `Nickname size exceeds ${MAX_NICKNAME_LENGTH} characters`, {
				method: 'saveUserProfile',
			});
		}
		userUpdater.set('nickname', nickname);
	} else {
		userUpdater.unset('nickname');
	}
};
