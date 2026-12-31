import type { IRiqtitRecord } from './IRiqtitRecord';

export interface ILivechatAgentActivity extends IRiqtitRecord {
	agentId: string;
	date: number;
	lastStartedAt: Date;
	availableTime: number;
	serviceHistory: IServiceHistory[];
	lastStoppedAt?: Date;
}

export interface IServiceHistory {
	startedAt: Date;
	stoppedAt: Date;
}
