import type { IRiqtitRecord } from '../IRiqtitRecord';

export interface IControl extends IRiqtitRecord {
	version: number;
	locked: boolean;
	hash?: string;
	buildAt?: string | Date;
	lockedAt?: string | Date;
}
