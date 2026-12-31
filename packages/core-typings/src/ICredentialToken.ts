import type { IRiqtitRecord } from './IRiqtitRecord';

export interface ICredentialToken extends IRiqtitRecord {
	userInfo: {
		username?: string;
		attributes?: any;
		profile?: Record<string, any>;
	};
	expireAt: Date;
}
