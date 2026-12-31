import type { AppsVideoConference } from '@riqtit/apps';
import type { VideoConference } from '@riqtit/core-typings';
import * as z from 'zod';

/**
 * Riqtit `VideoConference` <-> Apps-Engine `AppsVideoConference`.
 *
 * Both directions are a shallow pass-through clone, matching the legacy converter. Endpoints are
 * typed with `z.custom` so no runtime validation is added yet.
 */
export const VideoConferenceCodec = z.codec(z.custom<VideoConference>(), z.custom<AppsVideoConference>(), {
	decode: (call): AppsVideoConference => ({ ...call }) as unknown as AppsVideoConference,
	encode: (call): VideoConference => ({ ...call }) as unknown as VideoConference,
});
