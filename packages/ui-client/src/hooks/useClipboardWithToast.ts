import type { UseClipboardReturn } from '@riqtit/fuselage-hooks';
import { useClipboard, useStableCallback } from '@riqtit/fuselage-hooks';
import { useToastMessageDispatch } from '@riqtit/ui-contexts';
import { useTranslation } from 'react-i18next';

export function useClipboardWithToast(text: string): UseClipboardReturn {
	const { t } = useTranslation();
	const dispatchToastMessage = useToastMessageDispatch();

	return useClipboard(text, {
		onCopySuccess: useStableCallback(() => dispatchToastMessage({ type: 'success', message: t('Copied') })),
		onCopyError: useStableCallback((e?: Error) => dispatchToastMessage({ type: 'error', message: e })),
	});
}
