import type { IRiqtitRecord } from './IRiqtitRecord';

export interface ICustomSound extends IRiqtitRecord {
	name: string;
	extension: string;
	src?: string;
	random?: unknown;
}
