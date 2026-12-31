import type { LicenseLimitKind } from '@riqtit/core-typings';
import { useLicense } from '@riqtit/ui-client';

export const useShouldPreventAction = (action: LicenseLimitKind): boolean => {
	const { data: { preventedActions } = {} } = useLicense();

	return Boolean(preventedActions?.[action]);
};
