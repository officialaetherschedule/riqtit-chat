// Riqtit CE: no-op stub replacing Rocket.Chat EE module "ee/lib/misc/Utilities"
type CurlArgs = {
	url: string;
	method: string;
	params?: unknown;
	query?: unknown;
	content?: unknown;
	headers?: Record<string, string>;
	auth?: string;
};

export class Utilities {
	public static getI18nKeyForApp(i18nKey: string | undefined, appId: string): string {
		return i18nKey ? `${appId}_${i18nKey}` : appId;
	}

	public static curl({ url, method, params, query, content, headers, auth }: CurlArgs): string {
		const parts: string[] = [`curl -X ${method}`];

		for (const [name, value] of Object.entries(headers ?? {})) {
			parts.push(`--header '${name}: ${value}'`);
		}

		if (auth) {
			parts.push(`--header 'Authorization: ${auth}'`);
		}

		if (content !== undefined) {
			parts.push(`--header 'Content-Type: application/json'`);
			parts.push(`--data '${JSON.stringify(content)}'`);
		}

		if (params !== undefined) {
			parts.push(`--data '${JSON.stringify(params)}'`);
		}

		if (query !== undefined) {
			parts.push(`--data '${JSON.stringify(query)}'`);
		}

		parts.push(`'${url}'`);

		return parts.join(' ');
	}
}
