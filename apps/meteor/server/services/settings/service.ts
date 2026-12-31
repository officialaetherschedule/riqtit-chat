import type { ISettingsService } from '@riqtit/core-services';
import { ServiceClassInternal } from '@riqtit/core-services';
import type { SettingValue } from '@riqtit/core-typings';
import { Settings } from '@riqtit/models';

import { notifyOnSettingChangedById } from '../../lib/notifyListener';
import { settings } from '../../settings';
import { verifyFingerPrint } from '../../settings/misc';

export class SettingsService extends ServiceClassInternal implements ISettingsService {
	protected name = 'settings';

	async get<T extends SettingValue>(settingId: string): Promise<T> {
		return settings.get<T>(settingId);
	}

	async set<T extends SettingValue>(settingId: string, value: T): Promise<void> {
		const update = await Settings.updateValueById(settingId, value);
		if (update.modifiedCount) {
			void notifyOnSettingChangedById(settingId);
		}
	}

	override async started() {
		settings.change('Site_Url', () => {
			void verifyFingerPrint();
		});
	}
}
