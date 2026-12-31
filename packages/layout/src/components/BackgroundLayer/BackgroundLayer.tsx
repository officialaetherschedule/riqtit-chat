import type { ReactNode } from 'react';
import { useMemo } from 'react';

import { Wrapper } from './BackgroundLayer.styles';
import { useDarkMode } from '../../DarkModeProvider';
import { useLayoutContext } from '../../contexts/LayoutContext';

export type BackgroundLayerProps = {
	children?: ReactNode;
};

const BackgroundLayer = ({ children }: BackgroundLayerProps) => {
	const { background, backgroundDark = background } = useLayoutContext();
	const darkMode = useDarkMode();
	const backgroundColor = '#1F055C';
	const color = '#EDE9FB';
	const backgroundImage = useMemo(
		() =>
			(darkMode ? backgroundDark : background)
				? `url("${(darkMode ? backgroundDark : background).replace(/"/g, '%22')}")`
				: 'linear-gradient(135deg, #6B18D9 0%, #3A0B8C 32%, #1F055C 58%, #7C22E0 82%, #A855F7 100%)',
		[background, backgroundDark, darkMode],
	);

	return (
		<Wrapper color={color} backgroundImage={backgroundImage} backgroundColor={backgroundColor}>
			{children}
		</Wrapper>
	);
};

export default BackgroundLayer;
