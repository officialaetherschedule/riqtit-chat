import type { IAppServerOrchestrator } from '@riqtit/apps';
import { ExperimentalBridge } from '@riqtit/apps/dist/server/bridges/ExperimentalBridge';

export class AppExperimentalBridge extends ExperimentalBridge {
	constructor(protected readonly orch: IAppServerOrchestrator) {
		super();
	}
}
