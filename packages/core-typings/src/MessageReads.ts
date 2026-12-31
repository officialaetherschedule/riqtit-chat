import type { IMessage } from './IMessage/IMessage';
import type { IRiqtitRecord } from './IRiqtitRecord';
import type { IUser } from './IUser';

export interface MessageReads extends IRiqtitRecord {
	tmid: IMessage['_id'];
	ls: Date;
	userId: IUser['_id'];
}
