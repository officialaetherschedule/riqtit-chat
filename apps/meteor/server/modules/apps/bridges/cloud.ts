import type { IAppServerOrchestrator } from '@riqtit/apps';
import { CloudWorkspaceBridge } from '@riqtit/apps/dist/server/bridges/CloudWorkspaceBridge';
import type { IWorkspaceToken } from '@riqtit/apps-engine/definition/cloud/IWorkspaceToken';

import { getWorkspaceAccessTokenWithScope } from '../../../lib/cloud';

export class AppCloudBridge extends CloudWorkspaceBridge {
	constructor(private readonly orch: IAppServerOrchestrator) {
		super();
	}

	public async getWorkspaceToken(scope: string, appId: string): Promise<IWorkspaceToken> {
		this.orch.debugLog(`App ${appId} is getting the workspace's token`);

		const token = await getWorkspaceAccessTokenWithScope({ scope });

		return token;
	}
}
