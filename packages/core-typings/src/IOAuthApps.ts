import type { IRiqtitRecord } from './IRiqtitRecord';

export interface IOAuthApps extends IRiqtitRecord {
	name: string;
	active: boolean;
	clientId: string;
	clientSecret?: string;
	redirectUri: string;
	_createdAt: Date;
	_createdBy: {
		_id: string;
		username: string;
	};
	_updatedBy?: {
		_id: string;
		username?: string;
	} | null;
	appId?: string;
}
