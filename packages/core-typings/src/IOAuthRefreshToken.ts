import type { IRiqtitRecord } from './IRiqtitRecord';

export interface IOAuthRefreshToken extends IRiqtitRecord {
	refreshToken: string;
	expires?: Date;
	clientId: string;
	userId: string;
}
