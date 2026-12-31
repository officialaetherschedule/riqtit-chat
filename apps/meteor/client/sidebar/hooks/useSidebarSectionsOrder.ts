import { SIDEBAR_SYSTEM_GROUP_KEYS } from '@riqtit/core-typings';
import { useUserPreference } from '@riqtit/ui-contexts';

export const useSidebarSectionsOrder = (): readonly string[] =>
	useUserPreference<string[]>('sidebarSectionsOrder') ?? SIDEBAR_SYSTEM_GROUP_KEYS;
