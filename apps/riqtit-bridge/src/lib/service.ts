import type { IHttp, IHttpRequest, IHttpResponse } from '@riqtit/apps-engine/definition/accessors/IHttp';
import type { IRead } from '@riqtit/apps-engine/definition/accessors/IRead';

import { SETTING_APP_BASE_URL, SETTING_SERVICE_URL, SETTING_WEBHOOK_SECRET } from './config';
import { SIGNATURE_HEADER, TIMESTAMP_HEADER, USER_ID_HEADER, signBody } from './signing';

/**
 * Helpers for talking to the Riqtit Savings Engine (FastAPI service).
 */

export interface BridgeSettings {
	/** Base URL of the FastAPI service, without a trailing slash. */
	serviceUrl: string;
	/** Shared HMAC secret (contract §4). */
	webhookSecret: string;
	/** Public URL of the savings web UI, without a trailing slash (may be empty). */
	appBaseUrl: string;
}

function trimTrailingSlashes(value: string): string {
	return value.trim().replace(/\/+$/, '');
}

export async function readBridgeSettings(read: IRead): Promise<BridgeSettings> {
	const settingsReader = read.getEnvironmentReader().getSettings();

	const [serviceUrl, webhookSecret, appBaseUrl] = await Promise.all([
		settingsReader.getValueById(SETTING_SERVICE_URL),
		settingsReader.getValueById(SETTING_WEBHOOK_SECRET),
		settingsReader.getValueById(SETTING_APP_BASE_URL),
	]);

	return {
		serviceUrl: trimTrailingSlashes(String(serviceUrl ?? '')),
		webhookSecret: String(webhookSecret ?? ''),
		appBaseUrl: trimTrailingSlashes(String(appBaseUrl ?? '')),
	};
}

export function areSettingsConfigured(settings: BridgeSettings): boolean {
	return settings.serviceUrl.length > 0 && settings.webhookSecret.length > 0;
}

export interface SignedFetchOptions {
	/** JSON-serializable request body (omitted for GET). */
	body?: unknown;
	/** Acting chat user, sent as `x-riqtit-user-id` (contract §4). */
	userId?: string;
}

/**
 * Performs an HMAC-signed call against the savings service (contract §4.1).
 *
 * The body is serialized once and sent as the exact string that was signed —
 * `IHttpRequest.content` (a string) is transmitted verbatim by the host's
 * HTTP bridge, so the service's `request.body()` verification sees the same
 * bytes.
 */
export async function signedFetch(
	http: IHttp,
	method: 'GET' | 'POST',
	url: string,
	secret: string,
	options: SignedFetchOptions = {},
): Promise<IHttpResponse> {
	const rawBody = options.body === undefined ? '' : JSON.stringify(options.body);
	const { signature, timestamp } = signBody(secret, rawBody);

	const headers: { [key: string]: string } = {
		'content-type': 'application/json',
		[SIGNATURE_HEADER]: signature,
		[TIMESTAMP_HEADER]: timestamp,
	};

	if (options.userId) {
		headers[USER_ID_HEADER] = options.userId;
	}

	const request: IHttpRequest = {
		headers,
		content: rawBody,
	};

	if (method === 'GET') {
		return http.get(url, request);
	}

	return http.post(url, request);
}

/** Parses a service response body as JSON, tolerating both `data` and `content` shapes. */
export function parseJsonResponse<T>(response: IHttpResponse): T | undefined {
	if (response.data !== undefined && response.data !== null) {
		return response.data as T;
	}

	if (typeof response.content === 'string' && response.content.length > 0) {
		try {
			return JSON.parse(response.content) as T;
		} catch {
			return undefined;
		}
	}

	return undefined;
}

/** Extracts the error code from a FastAPI error body (`{"error": ...}` or `{"detail": {"error": ...}}`). */
export function extractErrorCode(payload: unknown): string | undefined {
	if (payload === null || typeof payload !== 'object') {
		return undefined;
	}

	const record = payload as Record<string, unknown>;
	if (typeof record.error === 'string') {
		return record.error;
	}

	if (record.detail !== null && typeof record.detail === 'object') {
		const detail = record.detail as Record<string, unknown>;
		if (typeof detail.error === 'string') {
			return detail.error;
		}
	}

	if (typeof record.detail === 'string') {
		return record.detail;
	}

	return undefined;
}

/** Human-readable messages for the error codes the bridge API can return. */
export function describeServiceError(statusCode: number, payload: unknown): string {
	const code = extractErrorCode(payload);
	switch (code) {
		case 'ERR_UNDERAGE_USER_FORBIDDEN':
			return 'You must be at least 18 years old to use Riqtit Savings.';
		case 'ERR_PROFILE_INCOMPLETE':
			return 'Your Riqtit Savings profile is incomplete — run /riqtit to finish it first.';
		case 'ERR_USER_UNKNOWN':
			return 'No Riqtit Savings account exists for your chat user yet. Open the savings web app once (Sign in with Riqtit) to create it, then try again.';
		case 'ERR_INVALID_GENDER':
			return 'The selected gender is not valid.';
		case 'ERR_INVALID_PHONE':
			return 'The phone number must be a valid E.164 mobile number, e.g. +233201234567.';
		case 'ERR_INVALID_VISIBILITY':
			return 'The selected visibility is not valid.';
		case 'ERR_INVALID_PURPOSE':
			return 'The selected payment purpose is not valid.';
		case 'ERR_NOT_FOUND':
			return 'The referenced group or goal was not found.';
		case 'ERR_WALLET_FROZEN':
			return 'Your savings wallet is frozen. Contact support.';
		default:
			return `The savings service rejected the request (HTTP ${statusCode}${code ? `, ${code}` : ''}).`;
	}
}

/** Shape of `GET /bridge/status` (INTEGRATION_CONTRACT §4.1). */
export interface BridgeStatusResponse {
	profile?: {
		user_exists?: boolean;
		profile_completed?: boolean;
		wallet_frozen?: boolean;
		trust_score?: number;
		missing_fields?: Array<string>;
	};
	groups?: Array<{
		id: string;
		name: string;
		state: string;
		slot_number?: number | null;
		member_state?: string | null;
		contribution_amount_pesewas?: number | null;
		current_cycle?: number | null;
		target_members?: number | null;
		deposit_balance_pesewas?: number | null;
	}>;
	goals?: Array<{
		id: string;
		name: string;
		state: string;
		target_pesewas?: number | null;
		saved_pesewas?: number | null;
	}>;
}

/** Fetches the acting user's savings status from the service. */
export async function fetchStatus(
	http: IHttp,
	settings: BridgeSettings,
	chatUserId: string,
): Promise<{ response: IHttpResponse; payload: BridgeStatusResponse | undefined }> {
	const url = `${settings.serviceUrl}/bridge/status?chat_user_id=${encodeURIComponent(chatUserId)}`;
	const response = await signedFetch(http, 'GET', url, settings.webhookSecret, { userId: chatUserId });
	return { response, payload: parseJsonResponse<BridgeStatusResponse>(response) };
}

/** True when the status payload says the profile still needs completing. */
export function isProfileIncomplete(payload: BridgeStatusResponse | undefined): boolean {
	return !payload?.profile?.profile_completed;
}
