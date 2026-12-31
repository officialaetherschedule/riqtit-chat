import type { IMessage } from '@riqtit/core-typings';
import { useStream } from '@riqtit/ui-contexts';
import { useEffect } from 'preact/hooks';

import { onMessage } from '../lib/room';

export const useRoomMessagesSubscription = (rid: string, token: string) => {
	const stream = useStream('room-messages');

	useEffect(() => {
		if (!rid) {
			return;
		}
		return stream(rid, (msg: IMessage) => {
			void onMessage(msg);
		});
	}, [rid, stream, token]);
};
