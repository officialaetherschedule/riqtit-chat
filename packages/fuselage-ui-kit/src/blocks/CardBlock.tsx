import { Box } from '@riqtit/fuselage';
import type * as UiKit from '@riqtit/ui-kit';
import { memo } from 'react';

import CardView from './CardView';
import type { BlockProps } from '../utils/BlockProps';

export type CardBlockProps = BlockProps<UiKit.CardBlock>;

const CardBlock = ({ className, block, surfaceRenderer }: CardBlockProps) => (
	<Box className={className} display='flex'>
		<CardView block={block} surfaceRenderer={surfaceRenderer} />
	</Box>
);

export default memo(CardBlock);
