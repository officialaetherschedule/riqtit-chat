import { Box } from '@riqtit/fuselage';
import { ActionLink } from '@riqtit/layout';
import { useSetting } from '@riqtit/ui-contexts';
import { Trans } from 'react-i18next';

export const LoginPoweredBy = () => {
	const hidePoweredBy = useSetting('Layout_Login_Hide_Powered_By', false);
	if (hidePoweredBy) {
		return null;
	}
	return (
		<Box marginBlockEnd='x16'>
			<Trans i18nKey='registration.page.poweredBy'>
				{'Powered by '}
				<ActionLink href='https://github.com/officialaetherschedule/riqtit-chat/' target='_blank' rel='noopener noreferrer'>
					Riqtit
				</ActionLink>
			</Trans>
		</Box>
	);
};

export default LoginPoweredBy;
