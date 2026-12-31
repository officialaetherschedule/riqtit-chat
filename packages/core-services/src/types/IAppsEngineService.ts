import type { IGetAppsFilter } from '@riqtit/apps/dist/server/IGetAppsFilter';
import type { IAppStorageItem } from '@riqtit/apps/dist/server/storage';
import type { AppStatus } from '@riqtit/apps-engine/definition/AppStatus';
import type { IAppInfo } from '@riqtit/apps-engine/definition/metadata';

export type AppStatusReport = {
	[appId: string]: { instanceId: string; isLocal: boolean; status: AppStatus }[];
};

export interface IAppsEngineService {
	isInitialized(): boolean;
	getApps(query: IGetAppsFilter): Promise<IAppInfo[] | undefined>;
	getAppStorageItemById(appId: string): Promise<IAppStorageItem | undefined>;
	getAppsStatusLocal(): Promise<{ appId: string; status: AppStatus }[]>;
	getAppsStatusInNodes(): Promise<AppStatusReport>;
}
