import type { IRiqtitRecord } from './IRiqtitRecord';

export interface ILivechatDepartmentAgents extends IRiqtitRecord {
	departmentId: string;
	departmentEnabled: boolean;
	agentId: string;
	username: string;
	count: number;
	order: number;
}
