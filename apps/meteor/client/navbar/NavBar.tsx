import { NavBar as NavBarComponent } from '@riqtit/fuselage';
import { useLayout } from '@riqtit/ui-contexts';

import NavBarControlsSection from './NavBarControls/NavBarControlsSection';
import NavBarNavigation from './NavBarNavigation';
import NavBarPagesSection from './NavBarPagesSection';

const NavBar = () => {
	const { navbar } = useLayout();

	return (
		<NavBarComponent aria-label='header'>
			{!navbar.searchExpanded && <NavBarPagesSection />}
			<NavBarNavigation />
			{!navbar.searchExpanded && <NavBarControlsSection />}
		</NavBarComponent>
	);
};

export default NavBar;
