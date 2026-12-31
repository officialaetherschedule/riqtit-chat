import type { Root } from '@riqtit/message-parser';

export const isParsedMessage = (text: string | Root): text is Root => Array.isArray(text) && text.length > 0;
