/**
 * @deprecated Riqtit does not phone home: no update service is configured,
 * so the check always reports "no updates, no alerts".
 */

export type UpdatesResponse = {
	versions: {
		version: string;
		security: boolean;
		infoUrl: string;
	}[];

	alerts: {
		id: string;
		priority: number;
		title: string;
		text: string;
		textArguments?: string[];
		modifiers: string[];
		infoUrl: string;
	}[];
};

export const getNewUpdates = async (): Promise<UpdatesResponse> => ({
	versions: [],
	alerts: [],
});
