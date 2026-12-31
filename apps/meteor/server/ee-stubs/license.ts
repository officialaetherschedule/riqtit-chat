// Riqtit CE: no-op stub replacing Rocket.Chat EE module "@rocket.chat/license"
import { createHash } from 'node:crypto';

import { settings } from '../settings/cached';

export class DuplicatedLicenseError extends Error {
	constructor() {
		super('Duplicated license');
		this.name = 'DuplicatedLicenseError';
	}
}

export class License {
	public static hasModule(_feature: string): boolean {
		return false;
	}

	public static hasValidLicense(): boolean {
		return false;
	}

	public static hasOfflineLicense(): boolean {
		return false;
	}

	public static getLicense(): undefined {
		return undefined;
	}

	public static getModules(): string[] {
		return [];
	}

	public static getTags(): { name: string }[] {
		return [];
	}

	public static getGuestPermissions(): string[] {
		return [];
	}

	public static getWorkspaceUrl(): string {
		return settings.get<string>('Site_Url') || '';
	}

	public static getHashedWorkspaceUrl(): string {
		const url = License.getWorkspaceUrl();
		return url ? createHash('sha256').update(url).digest('hex') : '';
	}

	public static async shouldPreventAction(_kind: string, _count?: number): Promise<boolean> {
		return false;
	}

	public static onLimitReached(_kind: string, _handler: () => Promise<void> | void): void {}

	public static onValidateLicense(_handler: () => Promise<void> | void): void {}

	public static onInvalidateLicense(_handler: () => Promise<void> | void): void {}

	public static onValidFeature(_feature: string, _handler: () => Promise<void> | void): void {}
}

export class AirGappedRestriction {
	public static computeRestriction(_token: string | undefined): void {}
}

export async function applyLicense(_license: string, _reset?: boolean): Promise<void> {}
