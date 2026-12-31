// Riqtit CE: no-op stub replacing Rocket.Chat EE module "@rocket.chat/media-calls"
import { EventEmitter } from 'node:events';

import type { CallPreventionRecord, IMediaCall, MediaCallContact } from '@rocket.chat/core-typings';
import type { CallFeature, ServerMediaCallSignal } from '@rocket.chat/media-signaling';

export type IceServerConfig = {
	urls: string | string[];
	username?: string;
	credential?: string;
};

export type IMediaCallServerSettings = {
	internalCalls?: {
		requireExtensions?: boolean;
		routeExternally?: string;
	};
	sip?: {
		enabled?: boolean;
		drachtio?: { host?: string; port?: number; secret?: string };
		sipServer?: { host?: string; port?: number };
	};
	resolveCallerName?: (uid: string, number: string) => Promise<string | undefined> | string | undefined;
	mobileRinging?: boolean;
	iceServers?: IceServerConfig[];
	permissionCheck?: (uid: string, callType: 'internal' | 'external' | 'any') => boolean | Promise<boolean>;
	isFeatureAvailableForUser?: (uid: string, feature: CallFeature) => boolean | Promise<boolean>;
};

export type PreCallCreatedHookParams = {
	caller: MediaCallContact;
	callee: MediaCallContact;
	createdBy: MediaCallContact;
	features: CallFeature[];
	parentCallId?: string;
	divertedBy?: MediaCallContact;
};

export type PreCallCreatedHookResult = {
	prevented: boolean;
	reason?: string;
	preventedBy?: CallPreventionRecord;
	features?: CallFeature[];
};

export type VoipPushNotificationType =
	| 'incoming_call'
	| 'answeredElsewhere'
	| 'declinedElsewhere'
	| 'remoteEnded'
	| 'unanswered';

export type VoipPushNotificationEventType = VoipPushNotificationType | 'new' | 'answer' | 'hangup' | 'reject';

class CallServerStub {
	public readonly emitter = new EventEmitter();

	public configure(_settings: IMediaCallServerSettings): void {}

	public setHooks(_hooks: { onPreCallCreated?: (params: PreCallCreatedHookParams) => Promise<PreCallCreatedHookResult> }): void {}

	public async receiveCallUpdate(_params: unknown): Promise<void> {}
}

export const callServer = new CallServerStub();

export async function getSignalsForExistingCall(
	_call: Pick<IMediaCall, '_id'>,
	_uid: string,
	_contractId: string,
): Promise<ServerMediaCallSignal[]> {
	return [];
}
