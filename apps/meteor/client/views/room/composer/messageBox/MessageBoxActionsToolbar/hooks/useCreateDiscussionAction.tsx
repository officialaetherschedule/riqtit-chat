import type { IRoom } from '@riqtit/core-typings';
import { isRoomFederated } from '@riqtit/core-typings';
import type { GenericMenuItemProps } from '@riqtit/ui-client';
import { useSetting, usePermission, useSetModal, useUserSubscription } from '@riqtit/ui-contexts';
import { useTranslation } from 'react-i18next';

import CreateDiscussion from '../../../../../../components/CreateDiscussion';

export const useCreateDiscussionAction = (disabled: boolean, room?: IRoom): GenericMenuItemProps => {
	const { t } = useTranslation();
	const setModal = useSetModal();

	if (!room) {
		throw new Error('Invalid room');
	}

	const parentRoomId = room.prid || room._id;

	const handleCreateDiscussion = () =>
		setModal(<CreateDiscussion onClose={() => setModal(null)} defaultParentRoom={parentRoomId} encryptedParentRoom={room?.encrypted} />);

	const discussionEnabled = useSetting('Discussion_enabled', true);
	const canStartDiscussion = usePermission('start-discussion', room._id);
	const canSstartDiscussionOtherUser = usePermission('start-discussion-other-user', room._id);
	const isParentRoomMember = Boolean(useUserSubscription(parentRoomId));

	const allowDiscussion = room && discussionEnabled && !isRoomFederated(room) && (canStartDiscussion || canSstartDiscussionOtherUser);

	return {
		id: 'create-discussion',
		content: t('Discussion'),
		icon: 'discussion',
		disabled: !allowDiscussion || !isParentRoomMember || disabled,
		...(allowDiscussion && !isParentRoomMember && { tooltip: t('Discussion_requires_parent_membership') }),
		onClick: handleCreateDiscussion,
	};
};
