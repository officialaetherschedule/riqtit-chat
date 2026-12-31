import type { IRiqtitRecord } from './IRiqtitRecord';

export interface IOEmbedCache extends IRiqtitRecord {
	data: any;
	updatedAt: Date; // TODO: this field name differs from `_updatedAt` on `IRiqtitRecord`, should we unify this?
}
