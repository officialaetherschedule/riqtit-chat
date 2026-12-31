import { RiqtitError } from './RiqtitError';

export class InvalidPreview extends RiqtitError<'error-invalid-preview'> {
	constructor(message = 'Preview Item must have an id, type, and value.', details?: string) {
		super('error-invalid-preview', message, details);
	}
}
