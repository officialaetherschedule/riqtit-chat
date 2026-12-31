export interface IRiqtitAssetConstraint {
	type: string;
	extensions: string[];
	width?: number;
	height?: number;
}

export interface IRiqtitAssetCache {
	path: string;
	cacheable: boolean;
	where: string;
	type: string;
	content?: Buffer;
	extension?: string;
	url: string;
	size?: number;
	uploadDate?: Date;
	contentType?: string;
	hash: string;
	sourceMapUrl?: string;
}

export interface IRiqtitAsset {
	label: string;
	constraints: IRiqtitAssetConstraint;
	defaultUrl?: string;
	url?: string;
	wizard?: {
		step: number;
		order: number;
	};
	cache?: IRiqtitAssetCache;
}

export interface IRiqtitAssets {
	logo: IRiqtitAsset;
	logo_dark: IRiqtitAsset;
	background: IRiqtitAsset;
	background_dark: IRiqtitAsset;
	favicon_ico: IRiqtitAsset;
	favicon: IRiqtitAsset;
	favicon_16: IRiqtitAsset;
	favicon_32: IRiqtitAsset;
	favicon_192: IRiqtitAsset;
	favicon_512: IRiqtitAsset;
	touchicon_180: IRiqtitAsset;
	touchicon_180_pre: IRiqtitAsset;
	tile_70: IRiqtitAsset;
	tile_144: IRiqtitAsset;
	tile_150: IRiqtitAsset;
	tile_310_square: IRiqtitAsset;
	tile_310_wide: IRiqtitAsset;
	safari_pinned: IRiqtitAsset;
	livechat_widget_logo: IRiqtitAsset;
}
