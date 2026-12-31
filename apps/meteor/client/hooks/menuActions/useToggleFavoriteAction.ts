import type { IRoom } from '@riqtit/core-typings';
import { useStableCallback } from '@riqtit/fuselage-hooks';
import { useEndpoint, useToastMessageDispatch } from '@riqtit/ui-contexts';

export const useToggleFavoriteAction = ({ rid, isFavorite }: { rid: IRoom['_id']; isFavorite: boolean }) => {
	const toggleFavorite = useEndpoint('POST', '/v1/rooms.favorite');
	const dispatchToastMessage = useToastMessageDispatch();

	const handleToggleFavorite = useStableCallback(async () => {
		try {
			await toggleFavorite({ roomId: rid, favorite: !isFavorite });
		} catch (error) {
			dispatchToastMessage({ type: 'error', message: error });
		}
	});

	return handleToggleFavorite;
};
