import type { IUser } from '@riqtit/core-typings';

import type { IAppsUser } from '../AppsEngine';

export interface IAppUsersConverter {
	convertById(userId: IUser['_id']): Promise<IAppsUser | undefined>;
	convertByUsername(username: IUser['username']): Promise<IAppsUser | undefined>;
	convertToApp(user: undefined | null): undefined;
	convertToApp(user: IUser): IAppsUser;
	convertToApp(user: IUser | undefined | null): IAppsUser | undefined;
	convertToRiqtit(user: undefined | null): undefined;
	convertToRiqtit(user: IAppsUser): IUser;
	convertToRiqtit(user: IAppsUser | undefined | null): IUser | undefined;
}
