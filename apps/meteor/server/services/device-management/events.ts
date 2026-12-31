import { Emitter } from '@riqtit/emitter';

export const deviceManagementEvents = new Emitter<{
	'device-login': { userId: string; userAgent: string; clientAddress: string };
}>();
