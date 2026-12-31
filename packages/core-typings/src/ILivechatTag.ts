import type { IRiqtitRecord } from './IRiqtitRecord';

export interface ILivechatTag extends IRiqtitRecord {
	name: string;
	description?: string;
	numDepartments: number;
	departments: Array<string>;
}

export type FindTagsResult = {
	tags: ILivechatTag[];
	count: number;
	offset: number;
	total: number;
};
