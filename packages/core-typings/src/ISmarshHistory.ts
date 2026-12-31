import type { IRiqtitRecord } from './IRiqtitRecord';

export interface ISmarshHistory extends IRiqtitRecord {
	lastRan: Date;
	lastResult: string;
}
