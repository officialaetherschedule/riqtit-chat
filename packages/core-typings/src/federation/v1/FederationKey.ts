import type { IRiqtitRecord } from '../../IRiqtitRecord';

export interface FederationKey extends IRiqtitRecord {
	_id: string;
	type: 'private' | 'public';
	key: string;
}
