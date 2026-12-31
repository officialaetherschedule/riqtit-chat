import type { IRoom, RoomType } from '@riqtit/core-typings';

import { RiqtitError } from './RiqtitError';

type RoomNotFoundErrorDetails =
	| { rid: IRoom['_id'] }
	| {
			type: RoomType;
			reference: string;
	  };

export class RoomNotFoundError extends RiqtitError<'room-not-found', RoomNotFoundErrorDetails> {
	constructor(message = 'Room not found', details: RoomNotFoundErrorDetails) {
		super('room-not-found', message, details);
	}
}
