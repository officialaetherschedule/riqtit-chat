import type { IRiqtitRecord } from './IRiqtitRecord';

export interface IRole extends IRiqtitRecord {
	description: string;
	mandatory2fa?: boolean;
	name: string;
	protected: boolean;
	scope: 'Users' | 'Subscriptions';
}
