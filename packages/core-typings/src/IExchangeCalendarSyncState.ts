import type { IRiqtitRecord } from './IRiqtitRecord';
import type { IUser } from './IUser';

export interface IExchangeCalendarSyncState extends IRiqtitRecord {
	uid: IUser['_id'];
	mailbox: string;
	provider: 'graph' | 'ews';
	syncWindowDays: number;
	windowStart: Date;
	cursor?: string;
	lastSyncAt?: Date;
	lastError?: string;
	lastErrorAt?: Date;
}
