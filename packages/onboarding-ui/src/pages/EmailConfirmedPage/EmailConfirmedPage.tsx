import { HeroLayout, HeroLayoutSubtitle, HeroLayoutTitle } from '@riqtit/layout';
import { useTranslation } from 'react-i18next';

const EmailConfirmedPage = () => {
	const { t } = useTranslation();

	return (
		<HeroLayout>
			<HeroLayoutTitle>{t('page.emailConfirmed.title')}</HeroLayoutTitle>
			<HeroLayoutSubtitle>{t('page.emailConfirmed.subtitle')}</HeroLayoutSubtitle>
		</HeroLayout>
	);
};

export default EmailConfirmedPage;
