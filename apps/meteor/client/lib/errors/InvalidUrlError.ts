import { RiqtitError } from './RiqtitError';

export class InvalidUrlError extends RiqtitError<'invalid-url'> {
	constructor(message = 'Invalid url', details?: string) {
		super('invalid-url', message, details);
	}
}
