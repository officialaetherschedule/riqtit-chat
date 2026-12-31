import { useStableCallback } from '@riqtit/fuselage-hooks';
import { useRouter } from '@riqtit/ui-contexts';

export const useViewRoomsAction = () => {
	const router = useRouter();
	return useStableCallback((key: string) => {
		return router.navigate(
			{
				name: 'admin-ABAC',
				params: {
					tab: 'rooms',
					context: '',
					id: '',
				},
				search: {
					searchTerm: key,
					type: 'attribute',
				},
			},
			{ replace: true },
		);
	});
};
