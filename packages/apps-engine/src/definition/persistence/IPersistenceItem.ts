import type { RiqtitAssociationRecord } from '../metadata';

export interface IPersistenceItem {
	appId: string;
	data: Record<string, unknown>;
	associations?: Array<RiqtitAssociationRecord>;
}
