import { NavBarItem } from '@riqtit/fuselage';
import { GenericMenu } from '@riqtit/ui-client';
import { useCurrentRoutePath } from '@riqtit/ui-contexts';
import type { HTMLAttributes } from 'react';
import { useTranslation } from 'react-i18next';

import { useMarketPlaceMenu } from './hooks/useMarketPlaceMenu';

export type NavBarItemMarketPlaceMenuProps = Omit<HTMLAttributes<HTMLElement>, 'is'>;

const NavBarItemMarketPlaceMenu = (props: NavBarItemMarketPlaceMenuProps) => {
	const { t } = useTranslation();
	const sections = useMarketPlaceMenu();

	const currentRoute = useCurrentRoutePath();

	return (
		<GenericMenu
			sections={sections}
			title={t('Marketplace')}
			is={NavBarItem}
			placement='bottom-start'
			icon='store'
			pressed={currentRoute?.includes('/marketplace')}
			{...props}
		/>
	);
};

export default NavBarItemMarketPlaceMenu;
