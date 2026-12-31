import type { IRoom } from '@riqtit/core-typings';

import { RiqtitError } from './RiqtitError';

type NotSubscribedToRoomErrorDetails = { rid: IRoom['_id'] };

export class NotSubscribedToRoomError extends RiqtitError<'not-subscribed-room', NotSubscribedToRoomErrorDetails> {
	declare public readonly reason: string;

	declare public readonly details: NotSubscribedToRoomErrorDetails;

	constructor(message = 'Not subscribed to this room', details: NotSubscribedToRoomErrorDetails) {
		super('not-subscribed-room', message, details);
	}
}
