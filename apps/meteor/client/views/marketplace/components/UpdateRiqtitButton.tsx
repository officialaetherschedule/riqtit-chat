import { Button } from '@riqtit/fuselage';
import { links } from '@riqtit/ui-client';
import { useTranslation } from 'react-i18next';

const UpdateRiqtitButton = () => {
	const { t } = useTranslation();

	return (
		<Button icon='new-window' variant='primary' is='a' href={links.updatingRiqtit} external>
			{t('Update')}
		</Button>
	);
};

export default UpdateRiqtitButton;
