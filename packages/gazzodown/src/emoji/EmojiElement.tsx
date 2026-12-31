import type * as MessageParser from '@riqtit/message-parser';
import { memo } from 'react';

import Emoji from './Emoji';

export type EmojiElementProps = MessageParser.Emoji;

const EmojiElement = (emoji: EmojiElementProps) => <Emoji {...emoji} />;

export default memo(EmojiElement);
