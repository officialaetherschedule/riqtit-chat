import type { VideoConferenceCapabilities } from '@riqtit/core-typings';
import { createRequiredContext } from '@riqtit/ui-media';

import type { useCallDevicePreview } from './useCallDevicePreview';

export type PreviewMediaState = {
	capabilities: VideoConferenceCapabilities;
	preview: ReturnType<typeof useCallDevicePreview>;
};

export const [PreviewMediaContextProvider, usePreviewMedia] = createRequiredContext<PreviewMediaState>('PreviewMedia');
