import type { ISetting } from '@riqtit/core-typings';
import { Settings, Users } from '@riqtit/models';
import type { UpdateFilter } from 'mongodb';

import { addMigration } from '../../lib/migrations';

addMigration({
	version: 349,
	name: 'Remove the stale Drafts sidebar group from the default sections order and from user sidebar categories',
	async up() {
		await Settings.updateOne({ _id: 'Accounts_Default_User_Preferences_sidebarSectionsOrder', value: { $type: 'array' } }, {
			$pull: { value: 'Drafts' },
		} as unknown as UpdateFilter<ISetting>);

		await Users.updateMany(
			{ 'settings.preferences.sidebarCategories': { $elemMatch: { _id: 'Drafts', default: true } } },
			{ $pull: { 'settings.preferences.sidebarCategories': { _id: 'Drafts', default: true } } },
		);
	},
});
