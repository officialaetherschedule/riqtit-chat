import type { IRiqtitRecord } from './IRiqtitRecord';

export interface ICronHistoryItem extends IRiqtitRecord {
	name: string;
	intendedAt: Date;
	startedAt: Date;
	finishedAt?: Date;
	result?: any;
	error?: any;
}
