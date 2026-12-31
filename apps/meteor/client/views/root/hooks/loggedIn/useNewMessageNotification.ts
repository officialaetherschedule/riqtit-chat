import type { AtLeast, ISubscription } from '@riqtit/core-typings';
import { useStableCallback } from '@riqtit/fuselage-hooks';
import { useNotificationSounds } from '@riqtit/ui-contexts';

export const useNewMessageNotification = () => {
	const notificationSounds = useNotificationSounds();

	const notifyNewMessage = useStableCallback((sub: AtLeast<ISubscription, 'rid'>) => {
		if (!sub || sub.audioNotificationValue === 'none') {
			return;
		}

		if (sub?.audioNotificationValue) {
			return notificationSounds.playNewMessageCustom(sub.audioNotificationValue);
		}

		notificationSounds.playNewMessage();
	});
	return notifyNewMessage;
};
