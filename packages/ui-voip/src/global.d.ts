import type { IRiqtitDesktop } from '@riqtit/desktop-api';

declare global {
	interface Window {
		RiqtitDesktop?: IRiqtitDesktop;
	}
}
