import type { IControl } from '@riqtit/core-typings';
import type { IMigrationsModel } from '@riqtit/model-typings';
import type { Db } from 'mongodb';

import { BaseRaw } from './BaseRaw';

export class MigrationsRaw extends BaseRaw<IControl> implements IMigrationsModel {
	constructor(db: Db) {
		super(db, 'migrations', undefined, {
			collectionNameResolver(name) {
				return name;
			},
		});
	}
}
