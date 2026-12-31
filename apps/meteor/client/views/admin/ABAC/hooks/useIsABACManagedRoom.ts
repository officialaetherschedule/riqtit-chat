import type { IRoom } from '@riqtit/core-typings';
import { isABACManagedRoom } from '@riqtit/core-typings';

import { useIsABACAvailable } from './useIsABACAvailable';

export const useIsABACManagedRoom = (room: Partial<IRoom>): boolean => {
	const isABACAvailable = useIsABACAvailable();
	return isABACAvailable && isABACManagedRoom(room);
};
