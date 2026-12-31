import type * as MessageParser from '@riqtit/message-parser';

import Emoji from './Emoji';

export type BigEmojiElementProps = MessageParser.Emoji;

const BigEmojiElement = (emoji: BigEmojiElementProps) => <Emoji big {...emoji} />;

export default BigEmojiElement;
