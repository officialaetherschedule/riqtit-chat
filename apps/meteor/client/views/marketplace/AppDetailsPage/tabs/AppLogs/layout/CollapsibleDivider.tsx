import { Box, Divider } from '@riqtit/fuselage';

/**
 * The rule that closes an entry of a collapsible panel.
 */
const CollapsibleDivider = () => (
	<Box is='dt'>
		<Divider flush />
	</Box>
);

export default CollapsibleDivider;
