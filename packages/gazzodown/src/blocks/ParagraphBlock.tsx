import type * as MessageParser from '@riqtit/message-parser';

import InlineElements from '../elements/InlineElements';

export type ParagraphBlockProps = {
	children: MessageParser.Inlines[];
};

const ParagraphBlock = ({ children }: ParagraphBlockProps) => (
	<div>
		<InlineElements>{children}</InlineElements>
	</div>
);

export default ParagraphBlock;
