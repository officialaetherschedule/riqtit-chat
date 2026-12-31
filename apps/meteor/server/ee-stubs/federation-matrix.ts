// Riqtit CE: no-op stub replacing Rocket.Chat EE module "@rocket.chat/federation-matrix"
import { randomBytes } from 'node:crypto';

/**
 * Matches Matrix-style federated usernames (`@user:domain.tld` or `user:domain.tld`).
 */
const FEDERATED_USERNAME_REGEX = /^@?[A-Za-z0-9._=+-]+:[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/;

export function generateEd25519RandomSecretKey(): Uint8Array {
	return randomBytes(32);
}

export function validateFederatedUsername(username: string): boolean {
	return FEDERATED_USERNAME_REGEX.test(username);
}
