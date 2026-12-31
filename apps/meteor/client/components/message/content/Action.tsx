import { IconButton } from '@riqtit/fuselage';
import type { ComponentProps } from 'react';

export type ActionProps = ComponentProps<typeof IconButton> & { icon: string };

const Action = (props: ActionProps) => <IconButton size='mini' {...props} />;

export default Action;
