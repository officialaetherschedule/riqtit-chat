import type { IRiqtitRecord } from './IRiqtitRecord';

export interface IEmojiCustom extends IRiqtitRecord {
	name: string;
	aliases: string[];
	extension: string;
	etag?: string;
}
