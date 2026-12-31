import { RiqtitError } from './RiqtitError';

export class UiKitTriggerTimeoutError extends RiqtitError<'trigger-timeout'> {
	constructor(message = 'Timeout', details: { triggerId: string; appId: string }) {
		super('trigger-timeout', message, details);
	}
}
