import type { IRiqtitRecord } from './IRiqtitRecord';

export interface IEmailMessageHistory extends IRiqtitRecord {
	email: string;
	createdAt?: Date;
}
