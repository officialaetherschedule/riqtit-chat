import type { IInternalFederationBridge } from '@riqtit/apps/dist/server/bridges/IInternalFederationBridge';
import { FederationKeys } from '@riqtit/models';

export class AppInternalFederationBridge implements IInternalFederationBridge {
	async getPrivateKey(): Promise<string | null> {
		return FederationKeys.getKey('private');
	}

	async getPublicKey(): Promise<string | null> {
		return FederationKeys.getKey('public');
	}
}
