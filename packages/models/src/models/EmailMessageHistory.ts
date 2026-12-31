import type { IEmailMessageHistory, RiqtitRecordDeleted } from '@riqtit/core-typings';
import type { IEmailMessageHistoryModel, InsertionModel } from '@riqtit/model-typings';
import type { Collection, Db, InsertOneResult, WithId, IndexDescription } from 'mongodb';

import { BaseRaw } from './BaseRaw';

export class EmailMessageHistoryRaw extends BaseRaw<IEmailMessageHistory> implements IEmailMessageHistoryModel {
	constructor(db: Db, trash?: Collection<RiqtitRecordDeleted<IEmailMessageHistory>>) {
		super(db, 'email_message_history', trash);
	}

	protected override modelIndexes(): IndexDescription[] {
		return [{ key: { createdAt: 1 }, expireAfterSeconds: 60 * 60 * 24 }];
	}

	async create({ _id, email }: InsertionModel<IEmailMessageHistory>): Promise<InsertOneResult<WithId<IEmailMessageHistory>>> {
		return this.insertOne({
			_id,
			email,
			createdAt: new Date(),
		});
	}
}
