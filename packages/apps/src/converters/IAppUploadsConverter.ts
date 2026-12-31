import type { IUpload } from '@riqtit/core-typings';

import type { IAppsUpload } from '../AppsEngine';

export interface IAppUploadsConverter {
	convertById(uploadId: string): Promise<IAppsUpload | undefined>;
	convertToApp(upload: undefined | null): Promise<undefined>;
	convertToApp(upload: IUpload): Promise<IAppsUpload>;
	convertToApp(upload: IUpload | undefined | null): Promise<IAppsUpload | undefined>;
	convertToRiqtit(upload: undefined | null): undefined;
	convertToRiqtit(upload: IAppsUpload): IUpload;
	convertToRiqtit(upload: IAppsUpload | undefined | null): IUpload | undefined;
}
