import { PersonalAccessTokensPage } from '@riqtit/ui-account';
import { usePermission } from '@riqtit/ui-contexts';

import NotAuthorizedPage from '../../notAuthorized/NotAuthorizedPage';

const AccountTokensRoute = () => {
	const canCreateTokens = usePermission('create-personal-access-tokens');

	if (!canCreateTokens) {
		return <NotAuthorizedPage />;
	}

	return <PersonalAccessTokensPage />;
};

export default AccountTokensRoute;
