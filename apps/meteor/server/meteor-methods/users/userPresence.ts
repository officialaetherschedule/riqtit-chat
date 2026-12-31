import { Presence } from '@riqtit/core-services';
import { UserStatus } from '@riqtit/core-typings';
import type { ServerMethods } from '@riqtit/ddp-client';
import { Meteor } from 'meteor/meteor';

declare module '@riqtit/ddp-client' {
	interface ServerMethods {
		'UserPresence:online'(): boolean | undefined;
		'UserPresence:away'(): boolean | undefined;
	}
}

Meteor.methods<ServerMethods>({
	'UserPresence:online'() {
		const { userId, connection } = this;
		if (!userId || !connection) {
			return;
		}
		return Presence.setConnectionStatus(userId, UserStatus.ONLINE, connection.id);
	},
	'UserPresence:away'() {
		const { userId, connection } = this;
		if (!userId || !connection) {
			return;
		}
		return Presence.setConnectionStatus(userId, UserStatus.AWAY, connection.id);
	},
});
