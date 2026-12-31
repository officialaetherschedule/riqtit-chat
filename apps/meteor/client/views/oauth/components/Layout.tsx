import { LayoutLogoImage, VerticalWizardLayout } from '@riqtit/layout';
import { useAssetWithDarkModePath, useSetting } from '@riqtit/ui-contexts';
import type { ReactNode } from 'react';

export type LayoutProps = {
	children?: ReactNode;
};

const Layout = ({ children }: LayoutProps) => {
	const hideLogo = useSetting('Layout_Login_Hide_Logo', false);
	const customLogo = useAssetWithDarkModePath('logo');
	const customBackground = useAssetWithDarkModePath('background');

	return (
		<VerticalWizardLayout
			background={customBackground}
			logo={!hideLogo && customLogo ? <LayoutLogoImage src={customLogo} alt='Logo' /> : undefined}
		>
			{children}
		</VerticalWizardLayout>
	);
};

export default Layout;
