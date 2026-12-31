import type { IMessage } from './IMessage/IMessage';
import type { IRiqtitRecord } from './IRiqtitRecord';

export interface IReport extends IRiqtitRecord {
	message: IMessage;
	description: string;
	ts: Date;
	userId: string;
}
