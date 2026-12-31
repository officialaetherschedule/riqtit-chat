import { useStableArray } from '@riqtit/fuselage-hooks';
import type { RoomToolboxActionConfig } from '@riqtit/ui-contexts';

import { roomActionHooks } from '../../../../ui';

export const useCoreRoomActions = () => {
	return useStableArray(
		roomActionHooks.map((roomActionHook) => roomActionHook()).filter((roomAction): roomAction is RoomToolboxActionConfig => !!roomAction),
	);
};
