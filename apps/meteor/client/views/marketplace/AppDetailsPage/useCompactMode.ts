import { useBreakpoints } from '@riqtit/fuselage-hooks';

export const useCompactMode = () => {
	const breakpoint = useBreakpoints();
	return !breakpoint.includes('lg');
};
