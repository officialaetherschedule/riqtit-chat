import type { IUser } from '@riqtit/core-typings';
import { getUserDisplayName } from '@riqtit/core-typings';
import { useSetting } from '@riqtit/ui-contexts';

export const useUserDisplayName = ({ name, username }: Pick<IUser, 'name' | 'username'>): string | undefined => {
	const useRealName = useSetting('UI_Use_Real_Name');

	return getUserDisplayName(name, username, !!useRealName);
};
