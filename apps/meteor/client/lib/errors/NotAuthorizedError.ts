import { RiqtitError } from './RiqtitError';

export class NotAuthorizedError extends RiqtitError<'not-authorized'> {
	constructor(message = 'Not authorized', details?: unknown) {
		super('not-authorized', message, details);
	}
}
