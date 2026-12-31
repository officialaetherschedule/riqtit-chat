import { Box } from '@riqtit/fuselage';
import { RiqtitLogo } from '@riqtit/logo';

import { useDarkMode } from '../../DarkModeProvider';
import { useLayoutContext } from '../../contexts/LayoutContext';

const LayoutLogo = () => {
	const { logo, logoDark = logo } = useLayoutContext();
	const isDark = useDarkMode();
	return (
		<Box width='100%' maxWidth={224}>
			{(isDark ? logoDark : logo) || <RiqtitLogo color={isDark ? 'var(--rcx-color-font-white, #ffffff)' : undefined} />}
		</Box>
	);
};

export default LayoutLogo;
