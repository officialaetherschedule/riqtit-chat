import { Users } from '@riqtit/models';

import { SystemLogger } from '../../../logger/system';

export const unsubscribe = async function (_id: string, createdAt: string): Promise<boolean> {
	if (_id && createdAt) {
		const affectedRows = (await Users.riqtitMailUnsubscribe(_id, createdAt)) === 1;

		SystemLogger.debug({
			msg: '[Mailer:Unsubscribe]',
			_id,
			createdAt,
			affectedRows,
		});

		return affectedRows;
	}
	return false;
};
