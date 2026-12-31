import { RiqtitError } from './RiqtitError';

export class PinMessagesNotAllowed extends RiqtitError<'error-pinning-message'> {
	constructor(message = 'Pinning messages is not allowed', details?: unknown) {
		super('error-pinning-message', message, details);
	}
}
