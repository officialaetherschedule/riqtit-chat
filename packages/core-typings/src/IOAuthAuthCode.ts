import type { IRiqtitRecord } from './IRiqtitRecord';

export interface IOAuthAuthCode extends IRiqtitRecord {
	authCode: string;
	clientId: string;
	userId: string;
	expires: Date;
	redirectUri: string;
	codeChallenge?: string;
	codeChallengeMethod?: string;
}
