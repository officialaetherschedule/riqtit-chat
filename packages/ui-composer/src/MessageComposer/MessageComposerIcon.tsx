import { Icon } from '@riqtit/fuselage';
import type { Keys } from '@riqtit/icons';
import type { HTMLAttributes } from 'react';

export type MessageComposerIconProps = { name: Keys } & Omit<HTMLAttributes<HTMLElement>, 'is' | 'color'>;

const MessageComposerIcon = ({ name, ...props }: MessageComposerIconProps) => <Icon name={name} size='x20' {...props} />;

export default MessageComposerIcon;
