import type { ISmarshHistory, RiqtitRecordDeleted } from '@riqtit/core-typings';
import type { ISmarshHistoryModel } from '@riqtit/model-typings';
import type { Db, Collection } from 'mongodb';

import { BaseRaw } from './BaseRaw';

export class SmarshHistoryRaw extends BaseRaw<ISmarshHistory> implements ISmarshHistoryModel {
	constructor(db: Db, trash?: Collection<RiqtitRecordDeleted<ISmarshHistory>>) {
		super(db, 'smarsh_history', trash);
	}
}
