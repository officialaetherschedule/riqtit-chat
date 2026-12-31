import type { SignedSupportedVersions } from '@riqtit/server-cloud-communication';
import type { Response } from '@riqtit/server-fetch';

/**
 * Riqtit ships without an upstream cloud/release service: no external
 * endpoint is contacted for supported-version tokens, so the workspace
 * supported-versions value is always undefined and nothing is cached.
 */

declare module '@riqtit/core-typings' {
	interface ILicenseV3 {
		supportedVersions?: SignedSupportedVersions;
	}
}

/** HELPERS */

export const wrapPromise = <T>(
	promise: Promise<T>,
): Promise<
	| {
			success: true;
			result: T;
	  }
	| {
			success: false;
			error: any;
	  }
> =>
	promise
		.then((result) => ({ success: true, result }) as const)
		.catch((error) => ({
			success: false,
			error,
		}));

export const handleResponse = async <T>(promise: Promise<Response>) => {
	return wrapPromise<T>(
		(async () => {
			const request = await promise;
			if (!request.ok) {
				if (request.size > 0) {
					throw new Error((await request.json()).error);
				}
				throw new Error(request.statusText);
			}

			return request.json();
		})(),
	);
};

const getSupportedVersionsToken = async () => undefined;

export const getCachedSupportedVersionsToken: {
	(): Promise<undefined>;
	reset: () => Promise<undefined>;
} = Object.assign(getSupportedVersionsToken, { reset: getSupportedVersionsToken });
