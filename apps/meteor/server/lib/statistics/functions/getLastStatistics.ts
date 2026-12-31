import type { IUser } from '@riqtit/core-typings';
import { Statistics } from '@riqtit/models';

import { hasPermissionAsync } from '../../authorization/hasPermission';
import { statistics } from '../lib/statistics';

export async function getLastStatistics({ userId, refresh }: { userId: IUser['_id']; refresh?: boolean }) {
	if (!(await hasPermissionAsync(userId, 'view-statistics'))) {
		throw new Error('error-not-allowed');
	}

	if (refresh) {
		return statistics.save();
	}
	return Statistics.findLast();
}
