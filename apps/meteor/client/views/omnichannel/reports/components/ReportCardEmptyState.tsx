import { States, StatesIcon, StatesTitle, StatesSubtitle } from '@riqtit/fuselage';
import type { Keys } from '@riqtit/icons';
import { useTranslation } from 'react-i18next';

type CardEmpryStateProps = {
	icon?: Keys;
	subtitle?: string;
};

export const ReportCardEmptyState = ({ icon, subtitle }: CardEmpryStateProps) => {
	const { t } = useTranslation();

	return (
		<States>
			<StatesIcon name={icon || 'dashboard'} />
			<StatesTitle>{t('No_data_available_for_the_selected_period')}</StatesTitle>
			{subtitle && <StatesSubtitle>{subtitle}</StatesSubtitle>}
		</States>
	);
};
