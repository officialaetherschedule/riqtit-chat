import type { IRiqtitRecord } from './IRiqtitRecord';

export interface ILivechatCustomField extends IRiqtitRecord {
	label: string;
	scope: 'visitor' | 'room';
	visibility: string;
	type?: string;
	regexp?: string;
	required?: boolean;
	defaultValue?: string;
	options?: string;
	public?: boolean;
	searchable?: boolean;
}
