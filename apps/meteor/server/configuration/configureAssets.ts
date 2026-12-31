import { RiqtitAssets } from '../lib/media/assets';
import type { ICachedSettings } from '../settings/CachedSettings';

export async function configureAssets(settings: ICachedSettings): Promise<void> {
	settings.watchByRegex(/^Assets_/, (key, value) => RiqtitAssets.processAsset(key, value));
}
