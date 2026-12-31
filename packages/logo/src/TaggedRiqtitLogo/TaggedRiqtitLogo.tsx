import colors from '@riqtit/fuselage-tokens/dist/colors.json';
import type { HTMLAttributes } from 'react';

import RiqtitLogo from '../RiqtitLogo';
import { LogoContainer, LogoTag } from './TaggedRiqtitLogo.styles';

type TaggedRiqtitLogoProps = {
	tagTitle?: string;
	tagBackground?: string;
	color?: string;
} & HTMLAttributes<HTMLDivElement>;

const TaggedRiqtitLogo = ({ tagTitle, tagBackground = colors.b500, color = colors.white, ...props }: TaggedRiqtitLogoProps) => (
	<LogoContainer {...props}>
		<RiqtitLogo />
		{tagTitle && (
			<LogoTag backgroundColor={tagBackground} color={color}>
				{tagTitle}
			</LogoTag>
		)}
	</LogoContainer>
);

export default TaggedRiqtitLogo;
