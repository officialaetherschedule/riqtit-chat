import type { IRole } from '@riqtit/core-typings';

export interface ITeamMemberParams {
	userId: string;
	roles?: Array<IRole['_id']> | null;
}
