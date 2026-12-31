import type { ILivechatTrigger, RiqtitRecordDeleted } from '@riqtit/core-typings';
import type { ILivechatTriggerModel } from '@riqtit/model-typings';
import type { Collection, FindCursor, Db, IndexDescription, UpdateResult } from 'mongodb';

import { BaseRaw } from './BaseRaw';

export class LivechatTriggerRaw extends BaseRaw<ILivechatTrigger> implements ILivechatTriggerModel {
	constructor(db: Db, trash?: Collection<RiqtitRecordDeleted<ILivechatTrigger>>) {
		super(db, 'livechat_trigger', trash);
	}

	protected override modelIndexes(): IndexDescription[] {
		return [{ key: { enabled: 1 } }];
	}

	findEnabled(): FindCursor<ILivechatTrigger> {
		return this.find({ enabled: true });
	}

	updateById(_id: string, data: Omit<ILivechatTrigger, '_id' | '_updatedAt'>): Promise<UpdateResult> {
		return this.updateOne({ _id }, { $set: data });
	}
}
