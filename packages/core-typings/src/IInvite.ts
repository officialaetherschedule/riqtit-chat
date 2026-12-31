import type { IRiqtitRecord } from './IRiqtitRecord';

export interface IInvite extends IRiqtitRecord {
	days: number;
	maxUses: number;
	rid: string;
	userId: string;
	createdAt: Date;
	expires: Date | null;
	uses: number;
	url: string;
}
