import { Button, ButtonGroup } from '@riqtit/fuselage';
import { Form, FormContainer, FormHeader, FormTitle } from '@riqtit/layout';
import { useDocumentTitle } from '@riqtit/ui-client';
import { useTranslation } from 'react-i18next';

import type { DispatchLoginRouter } from './hooks/useLoginRouter';

export type GuestFormProps = { setLoginRoute: DispatchLoginRouter };

const GuestForm = ({ setLoginRoute }: GuestFormProps) => {
	const { t } = useTranslation();
	useDocumentTitle(t('registration.component.login'), false);

	return (
		<Form>
			<FormHeader>
				<FormTitle>{t('registration.page.guest.chooseHowToJoin')}</FormTitle>
			</FormHeader>
			<FormContainer>
				<ButtonGroup large stretch vertical>
					<Button variant='primary' onClick={() => setLoginRoute('login')}>
						{t('registration.page.guest.loginWithRiqtit')}
					</Button>
					<Button onClick={() => setLoginRoute('anonymous')}>{t('registration.page.guest.continueAsGuest')}</Button>
				</ButtonGroup>
			</FormContainer>
		</Form>
	);
};

export default GuestForm;
