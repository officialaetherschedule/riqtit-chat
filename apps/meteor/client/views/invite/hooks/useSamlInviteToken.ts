import { useSessionStorage } from '@riqtit/fuselage-hooks';
import { useRouteParameter } from '@riqtit/ui-contexts';

const KEY = 'saml_invite_token';

export const useSamlInviteToken = () => {
	const token = useRouteParameter('hash');
	return useSessionStorage(KEY, token || null);
};
