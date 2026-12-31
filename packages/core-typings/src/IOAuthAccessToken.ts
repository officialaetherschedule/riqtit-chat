import type { IRiqtitRecord } from './IRiqtitRecord';

export interface IOAuthAccessToken extends IRiqtitRecord {
	accessToken: string;
	expires?: Date;
	clientId: string;
	userId: string;
	refreshToken?: string;
	refreshTokenExpiresAt?: Date;
}
