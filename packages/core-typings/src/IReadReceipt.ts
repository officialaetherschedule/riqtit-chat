import type { IMessage } from './IMessage/IMessage';
import type { IRiqtitRecord } from './IRiqtitRecord';
import type { IRoom } from './IRoom';
import type { IUser } from './IUser';

export interface IReadReceipt extends IRiqtitRecord {
	token?: string;
	messageId: IMessage['_id'];
	roomId: IRoom['_id'];
	userId: IUser['_id'];
	ts: Date;
}

export interface IReadReceiptWithUser extends IReadReceipt {
	user?: Pick<IUser, '_id' | 'name' | 'username'> | undefined;
}
