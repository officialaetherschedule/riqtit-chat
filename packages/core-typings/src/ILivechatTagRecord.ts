import type { IRiqtitRecord } from './IRiqtitRecord';

export interface ILivechatTagRecord extends IRiqtitRecord {
	name: string;
	description: string;
	numDepartments: number;
	departments: Array<string>;
}
