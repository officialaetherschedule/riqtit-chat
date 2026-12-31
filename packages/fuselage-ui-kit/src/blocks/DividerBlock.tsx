import { Divider } from '@riqtit/fuselage';
import type * as UiKit from '@riqtit/ui-kit';
import { memo } from 'react';

import type { BlockProps } from '../utils/BlockProps';

export type DividerBlockProps = BlockProps<UiKit.DividerBlock>;

const DividerBlock = ({ className }: DividerBlockProps) => <Divider className={className} flush />;

export default memo(DividerBlock);
