import { createHmac, timingSafeEqual } from 'crypto';

/**
 * HMAC-SHA256 helpers implementing the machine-auth contract
 * (INTEGRATION_CONTRACT §4): every signed request carries
 *
 *   x-riqtit-signature: hex hmac-sha256(secret, timestamp + "." + raw_body)
 *   x-riqtit-timestamp: unix seconds; reject when |now - ts| > 300
 *
 * NOTE: the node built-in `crypto` module is permitted inside the Apps-Engine
 * sandbox — it is whitelisted both in
 * packages/apps/src/server/compiler/modules/index.ts (`AllowedInternalModules.crypto`)
 * and in packages/apps/node-runtime/src/lib/require.ts (`ALLOWED_MODULES`) —
 * so no pure-TypeScript HMAC fallback is required.
 */

export const SIGNATURE_HEADER = 'x-riqtit-signature';
export const TIMESTAMP_HEADER = 'x-riqtit-timestamp';
export const USER_ID_HEADER = 'x-riqtit-user-id';

/** Maximum tolerated clock skew, in seconds (contract §4). */
export const MAX_TIMESTAMP_SKEW_SECONDS = 300;

export function currentUnixTimestamp(): string {
	return String(Math.floor(Date.now() / 1000));
}

/** Computes `hex(hmac-sha256(secret, timestamp + "." + rawBody))`. */
export function hmacSignature(secret: string, timestamp: string, rawBody: string): string {
	return createHmac('sha256', secret).update(`${timestamp}.${rawBody}`, 'utf8').digest('hex');
}

export interface SignedHeaders {
	signature: string;
	timestamp: string;
}

/** Signs a raw body with the current unix timestamp (bridge → service direction). */
export function signBody(secret: string, rawBody: string, timestamp: string = currentUnixTimestamp()): SignedHeaders {
	return {
		signature: hmacSignature(secret, timestamp, rawBody),
		timestamp,
	};
}

function safeEqual(a: string, b: string): boolean {
	const bufferA = Buffer.from(a, 'utf8');
	const bufferB = Buffer.from(b, 'utf8');
	return bufferA.length === bufferB.length && timingSafeEqual(bufferA, bufferB);
}

/**
 * Verifies an inbound signed request (service → bridge direction).
 *
 * The signed bytes may be reconstructed in more than one canonical form when
 * the host has already parsed the raw body (see `canonicalJsonCandidates`),
 * so every candidate is checked and any match accepted.
 */
export function verifySignedBody(
	secret: string,
	signature: string | undefined,
	timestamp: string | undefined,
	rawBodyCandidates: Array<string>,
	maxSkewSeconds: number = MAX_TIMESTAMP_SKEW_SECONDS,
): boolean {
	if (!secret || !signature || !timestamp) {
		return false;
	}

	const parsedTimestamp = Number.parseInt(timestamp, 10);
	if (!Number.isFinite(parsedTimestamp)) {
		return false;
	}

	const skew = Math.abs(Math.floor(Date.now() / 1000) - parsedTimestamp);
	if (skew > maxSkewSeconds) {
		return false;
	}

	return rawBodyCandidates.some((rawBody) => safeEqual(hmacSignature(secret, timestamp, rawBody), signature));
}
