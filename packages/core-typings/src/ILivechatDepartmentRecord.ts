import type { IRiqtitRecord } from './IRiqtitRecord';

/** @deprecated */
export interface ILivechatDepartmentRecord extends IRiqtitRecord {
	name: string;
	enabled: boolean;
	description?: string;
	showOnRegistration: boolean;
	showOnOfflineForm: boolean;
	requestTagBeforeClosingChat?: boolean;
	email: string;
	chatClosingTags?: string[];
	offlineMessageChannelName: string;
	numAgents: number;
	businessHourId?: string;
	fallbackForwardDepartment?: string;
	departmentsAllowedToForward?: string[];
	// extra optional fields
	[k: string]: any;
}
