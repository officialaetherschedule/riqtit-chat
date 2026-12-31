import type { IRoom } from '@riqtit/core-typings';
import { isRoomFederated } from '@riqtit/core-typings';
import { usePermission, useUser } from '@riqtit/ui-contexts';

import * as Federation from '../../../../../lib/federation/Federation';
import { useRoomSubscription } from '../../../contexts/RoomContext';

export const useCanEditRoom = (room: IRoom) => {
	const user = useUser();
	const subscription = useRoomSubscription();

	const hasPermissionToEdit = usePermission('edit-room', room._id);
	const isFederated = isRoomFederated(room);
	const canEdit =
		user && isFederated ? Federation.isEditableByTheUser(user, room, subscription) && hasPermissionToEdit : hasPermissionToEdit;

	return canEdit;
};
