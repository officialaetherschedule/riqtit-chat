import { LivechatDepartment } from '@riqtit/models';
import { makeFunction } from '@riqtit/patch-injection';

export const isDepartmentCreationAvailable = makeFunction(async (): Promise<boolean> => {
	// Only one department can exist at a time
	return (await LivechatDepartment.countTotal()) === 0;
});
