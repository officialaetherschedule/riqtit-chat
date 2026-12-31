import * as Messenger from '@riqtit/apps/base-runtime/dist/lib/messenger';

export default function registerErrorListeners() {
	process.on('uncaughtException', (error: Error, origin: 'uncaughtException' | 'unhandledRejection') => {
		Messenger.sendNotification({
			method: origin,
			params: [error.stack || error],
		});
	});
}
