import type { IRiqtitRecord } from './IRiqtitRecord';

export interface ICustomEmojiDescriptor extends IRiqtitRecord {
	name: string;
	aliases: string;
	extension: string;
}
