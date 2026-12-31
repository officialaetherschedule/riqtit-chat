import type { IRoom, RoomType } from '@riqtit/core-typings';

import { RiqtitError } from './RiqtitError';

type OldUrlRoomErrorDetails =
	| { rid: IRoom['_id'] }
	| {
			type: RoomType;
			reference: string;
	  };

export class OldUrlRoomError extends RiqtitError<'old-url-format', OldUrlRoomErrorDetails> {
	constructor(message = 'Old Url Format', details: OldUrlRoomErrorDetails) {
		super('old-url-format', message, details);
	}
}
