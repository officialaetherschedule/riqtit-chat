import { Emitter } from '@riqtit/emitter';

class NotificationPermissionEmitter extends Emitter {
	allowed: boolean;
}
export const notificationManager = new NotificationPermissionEmitter();
