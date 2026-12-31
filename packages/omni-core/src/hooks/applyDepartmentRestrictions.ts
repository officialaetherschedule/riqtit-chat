import type { ILivechatDepartment } from '@riqtit/core-typings';
import { makeFunction } from '@riqtit/patch-injection';
import type { FilterOperators } from 'mongodb';

export const applyDepartmentRestrictions = makeFunction(async (query: FilterOperators<ILivechatDepartment> = {}, _userId: string) => {
	return query;
});
