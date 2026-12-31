import type { IRiqtitRecord } from '../IRiqtitRecord';

export interface IWorkspaceCredentials extends IRiqtitRecord {
	scope: string;
	expirationDate: Date;
	accessToken: string;
}
