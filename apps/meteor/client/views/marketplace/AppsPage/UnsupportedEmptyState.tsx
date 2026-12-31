import { States, StatesIcon, StatesTitle, StatesSubtitle, StatesActions, Button, Stack } from '@riqtit/fuselage';
import { links } from '@riqtit/ui-client';
import { usePermission } from '@riqtit/ui-contexts';
import { useTranslation } from 'react-i18next';

import UpdateRiqtitButton from '../components/UpdateRiqtitButton';

const UnsupportedEmptyState = () => {
	const isAdmin = usePermission('manage-apps');
	const { t } = useTranslation();

	const title = isAdmin ? t('Update_to_access_marketplace') : t('Marketplace_unavailable');
	const description = isAdmin ? t('Update_to_access_marketplace_description') : t('Marketplace_unavailable_description');

	return (
		<Stack grow justify='center'>
			<States>
				<StatesIcon name='warning' />
				<StatesTitle>{title}</StatesTitle>
				<StatesSubtitle>{description}</StatesSubtitle>
				<StatesActions>
					<Button variant='secondary' is='a' href={links.go.supportPrerequisites} external>
						{t('Learn_more')}
					</Button>
					{isAdmin && <UpdateRiqtitButton />}
				</StatesActions>
			</States>
		</Stack>
	);
};

export default UnsupportedEmptyState;
