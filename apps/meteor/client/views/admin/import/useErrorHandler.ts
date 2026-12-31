import { useStableCallback } from '@riqtit/fuselage-hooks';
import { useToastMessageDispatch } from '@riqtit/ui-contexts';

export const useErrorHandler = () => {
	const dispatchToastMessage = useToastMessageDispatch();

	return useStableCallback((error: unknown, defaultMessage?: unknown) => {
		console.error(error);

		dispatchToastMessage({ type: 'error', message: error ?? defaultMessage });
	});
};
