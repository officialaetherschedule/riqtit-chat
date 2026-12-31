import { useHasLicenseModule } from '@riqtit/ui-client';
import { useSetting } from '@riqtit/ui-contexts';

export const useIsABACAvailable = () => {
	const { data: hasABAC = false } = useHasLicenseModule('abac');
	const isABACSettingEnabled = useSetting('ABAC_Enabled', false);

	return hasABAC && isABACSettingEnabled;
};
