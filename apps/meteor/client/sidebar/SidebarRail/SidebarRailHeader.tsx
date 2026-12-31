import { Box, NavBar as NavBarComponent, NavBarSection } from '@riqtit/fuselage';
import { useUser } from '@riqtit/ui-contexts';
import { useVideoConfWindowEnabled } from '@riqtit/ui-video-conf';
import { useTranslation } from 'react-i18next';

import NavBarItemOngoingCalls from '../../navbar/NavBarItemOngoingCalls';
import NavBarNavigation from '../../navbar/NavBarNavigation';

const SidebarRailHeader = () => {
	const { t } = useTranslation();
	const user = useUser();
	const showOngoingCalls = useVideoConfWindowEnabled();

	return (
		<NavBarComponent aria-label={t('Sidebar_rail_header')} style={{ paddingInline: '0.5rem' }}>
			<NavBarSection>
				<Box is='img' src='/images/logo/icon.svg' alt='Riqtit' size='x28' />
			</NavBarSection>
			<NavBarNavigation />
			<NavBarSection>{user && showOngoingCalls && <NavBarItemOngoingCalls />}</NavBarSection>
		</NavBarComponent>
	);
};

export default SidebarRailHeader;
