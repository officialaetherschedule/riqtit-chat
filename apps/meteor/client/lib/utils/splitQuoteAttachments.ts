import type { MessageAttachment } from '@riqtit/core-typings';
import { isQuoteAttachment } from '@riqtit/core-typings';

export const splitQuoteAttachments = (attachments: MessageAttachment[] = []) => ({
	quotes: attachments.filter(isQuoteAttachment),
	attachments: attachments.filter((attachment) => !isQuoteAttachment(attachment)),
});
