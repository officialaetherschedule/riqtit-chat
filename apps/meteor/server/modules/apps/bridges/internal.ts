import type { IAppServerOrchestrator, IAppsSetting } from '@riqtit/apps';
import { InternalBridge } from '@riqtit/apps/dist/server/bridges/InternalBridge';
import type { ISetting, ISubscription } from '@riqtit/core-typings';
import { Settings, Subscriptions } from '@riqtit/models';
import { isTruthy } from '@riqtit/tools';

import { deasyncPromise } from '../../../deasync/deasync';

export class AppInternalBridge extends InternalBridge {
	constructor(private readonly orch: IAppServerOrchestrator) {
		super();
	}

	protected getUsernamesOfRoomByIdSync(roomId: string): Array<string> {
		return deasyncPromise(this.getUsernamesOfRoomById(roomId));
	}

	protected async getUsernamesOfRoomById(roomId: string): Promise<Array<string>> {
		// This function will be converted to sync inside the apps-engine code
		// TODO: Track Deprecation

		if (!roomId) {
			return [];
		}

		const records = await Subscriptions.findByRoomIdWhenUsernameExists(roomId, {
			projection: {
				'u.username': 1,
			},
		}).toArray();

		if (!records || records.length === 0) {
			return [];
		}

		return records.map((s: ISubscription) => s.u.username).filter(isTruthy);
	}

	protected async getWorkspacePublicKey(): Promise<IAppsSetting> {
		// #TODO: #AppsEngineTypes - Remove explicit types and typecasts once the apps-engine definition/implementation mismatch is fixed.
		const publicKeySetting: ISetting | null = await Settings.findOneById('Cloud_Workspace_PublicKey');

		return this.orch
			.getConverters()
			?.get('settings')
			.convertToApp(publicKeySetting as ISetting);
	}
}
