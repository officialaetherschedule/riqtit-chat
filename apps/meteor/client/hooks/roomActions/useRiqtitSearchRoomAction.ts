import type { RoomToolboxActionConfig } from '@riqtit/ui-contexts';
import { lazy, useMemo } from 'react';

const MessageSearchTab = lazy(() => import('../../views/room/contextualBar/MessageSearchTab'));

export const useRiqtitSearchRoomAction = () => {
	return useMemo(
		(): RoomToolboxActionConfig => ({
			id: 'riqtit-search',
			groups: ['channel', 'group', 'direct', 'direct_multiple', 'live', 'team'],
			title: 'Search_Messages',
			icon: 'magnifier',
			tabComponent: MessageSearchTab,
			order: 5,
		}),
		[],
	);
};
