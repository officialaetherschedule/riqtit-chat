import type { IMessage } from '@riqtit/core-typings';
import { MessageSystemBlock } from '@riqtit/fuselage';
import type { TranslationKey } from '@riqtit/ui-contexts';

import Attachments from '../../content/Attachments';
import MessageActions from '../../content/MessageActions';

type SystemMessageContentProps = {
	message: IMessage;
};

const SystemMessageContent = ({ message }: SystemMessageContentProps) => (
	<>
		{message.attachments && (
			<MessageSystemBlock>
				<Attachments attachments={message.attachments} />
			</MessageSystemBlock>
		)}
		{!!message.actionLinks?.length && (
			<MessageActions
				message={message}
				actions={message.actionLinks.map(({ method_id: methodId, i18nLabel, ...action }) => ({
					methodId,
					i18nLabel: i18nLabel as TranslationKey,
					...action,
				}))}
			/>
		)}
	</>
);

export default SystemMessageContent;
