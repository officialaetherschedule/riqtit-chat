import type { IHttp } from '@riqtit/apps-engine/definition/accessors/IHttp';
import { HttpStatusCode } from '@riqtit/apps-engine/definition/accessors/IHttp';
import type { IModify } from '@riqtit/apps-engine/definition/accessors/IModify';
import type { IPersistence } from '@riqtit/apps-engine/definition/accessors/IPersistence';
import type { IRead } from '@riqtit/apps-engine/definition/accessors/IRead';
import { ApiEndpoint } from '@riqtit/apps-engine/definition/api/ApiEndpoint';
import { ApiSecurity, ApiVisibility } from '@riqtit/apps-engine/definition/api/IApi';
import type { IApi } from '@riqtit/apps-engine/definition/api/IApi';
import type { IApiEndpointInfo } from '@riqtit/apps-engine/definition/api/IApiEndpointInfo';
import type { IApiRequest } from '@riqtit/apps-engine/definition/api/IRequest';
import type { IApiResponse, IApiResponseJSON } from '@riqtit/apps-engine/definition/api/IResponse';
import type { IApp } from '@riqtit/apps-engine/definition/IApp';
import type { ITextObject } from '@riqtit/apps-engine/definition/uikit/blocks/Objects';

import { contextBlock, dividerBlock, fieldRow, markdown, sectionBlock } from '../lib/blocks';
import type { Block } from '../lib/blocks';
import { APP_ALIAS, SETTING_WEBHOOK_SECRET } from '../lib/config';
import { canonicalJsonCandidates } from '../lib/canonicalJson';
import { sendAppCard } from '../lib/messaging';
import { SIGNATURE_HEADER, TIMESTAMP_HEADER, verifySignedBody } from '../lib/signing';

/**
 * Receipt endpoint (INTEGRATION_CONTRACT §4.2).
 *
 * The savings service POSTs HMAC-signed receipt cards here and the app renders
 * them as uneditable system messages ("Riqtit Savings" alias) in the group's
 * room.
 *
 * NOTE on the mount path: the Apps-Engine public API URL is
 * `/api/apps/public/{appId}/{path}` where `{appId}` is the app's installed id
 * (the AppApisBridge keys the express router by `app.getID()`), so this
 * endpoint lives at `/api/apps/public/<this app's uuid id>/receipts`. The
 * savings service's receipt poster currently hardcodes the slug form
 * `/api/apps/public/riqtit-bridge/receipts`; at deployment either point the
 * service at the app's real id (see README) or adjust its URL — the contract
 * itself defers to the Apps-Engine mount ("actual mount path per Apps-Engine
 * IApi").
 *
 * NOTE on security: the API is registered with `ApiVisibility.PUBLIC` and
 * `ApiSecurity.UNSECURE` and the endpoint does not set `authRequired` — the
 * request itself is authenticated by the HMAC-SHA256 signature plus the 300s
 * timestamp window, verified below, exactly as the contract prescribes.
 */
export class ReceiptsApi extends ApiEndpoint {
	public path = 'receipts';

	constructor(app: IApp) {
		super(app);
	}

	public async post(
		request: IApiRequest,
		_endpoint: IApiEndpointInfo,
		read: IRead,
		modify: IModify,
		_http: IHttp,
		_persis: IPersistence,
	): Promise<IApiResponse> {
		try {
			return await this.handleReceipt(request, read, modify);
		} catch (error) {
			this.app.getLogger().error('Error while processing a savings receipt:', error);
			return this.reject(HttpStatusCode.INTERNAL_SERVER_ERROR, 'ERR_INTERNAL_ERROR');
		}
	}

	private async handleReceipt(request: IApiRequest, read: IRead, modify: IModify): Promise<IApiResponse> {
		const secretValue = await read.getEnvironmentReader().getSettings().getValueById(SETTING_WEBHOOK_SECRET);
		const secret = String(secretValue ?? '');
		if (!secret) {
			return this.reject(HttpStatusCode.UNAUTHORIZED, 'ERR_BRIDGE_SECRET_UNSET');
		}

		const signature = getHeader(request.headers, SIGNATURE_HEADER);
		const timestamp = getHeader(request.headers, TIMESTAMP_HEADER);

		// The host parses the raw body before the app sees it (bodyParser.json),
		// so the signed bytes are reconstructed canonically and each candidate
		// is verified — see src/lib/canonicalJson.ts.
		const verified = verifySignedBody(secret, signature, timestamp, canonicalJsonCandidates(request.content));
		if (!verified) {
			return this.reject(HttpStatusCode.UNAUTHORIZED, 'ERR_INVALID_SIGNATURE');
		}

		const payload = parseReceiptPayload(request.content);
		if (!payload) {
			return this.reject(HttpStatusCode.BAD_REQUEST, 'ERR_INVALID_PAYLOAD');
		}

		const roomId = payload.room_id;
		if (!roomId) {
			return this.reject(HttpStatusCode.BAD_REQUEST, 'ERR_MISSING_ROOM');
		}

		const room = await read.getRoomReader().getById(roomId);
		if (!room) {
			return this.reject(HttpStatusCode.NOT_FOUND, 'ERR_UNKNOWN_ROOM');
		}

		const title = typeof payload.title === 'string' && payload.title.trim().length > 0 ? payload.title.trim() : 'Riqtit Savings Receipt';
		const blocks = buildReceiptBlocks(payload, title);

		try {
			await sendAppCard(modify, read, room, blocks, title);
		} catch (error) {
			this.app.getLogger().error('Error while posting a savings receipt card:', error);
			return this.reject(HttpStatusCode.INTERNAL_SERVER_ERROR, 'ERR_POST_FAILED');
		}

		return this.json({
			status: HttpStatusCode.OK,
			content: { ok: true, posted_to: room.id, alias: APP_ALIAS },
		});
	}

	private reject(status: HttpStatusCode, code: string): IApiResponse {
		const response: IApiResponseJSON = { status, content: { error: code } };
		return this.json(response);
	}
}

interface ReceiptPayload {
	type?: string;
	group_id?: string;
	room_id?: string;
	occurred_at?: string;
	actor_user_id?: string | null;
	title?: string;
	fields?: Array<{ label?: unknown; value?: unknown }>;
	rule_hash?: string | null;
	rules?: Record<string, unknown> | null;
}

function parseReceiptPayload(content: unknown): ReceiptPayload | undefined {
	if (typeof content === 'string') {
		try {
			const parsed: unknown = JSON.parse(content);
			return typeof parsed === 'object' && parsed !== null ? (parsed as ReceiptPayload) : undefined;
		} catch {
			return undefined;
		}
	}

	if (typeof content === 'object' && content !== null) {
		return content as ReceiptPayload;
	}

	return undefined;
}

function getHeader(headers: { [key: string]: string }, name: string): string | undefined {
	const lowerCased = name.toLowerCase();
	for (const [key, value] of Object.entries(headers)) {
		if (key.toLowerCase() === lowerCased) {
			return value;
		}
	}

	return undefined;
}

function buildReceiptBlocks(payload: ReceiptPayload, title: string): Array<Block> {
	const blocks: Array<Block> = [];

	blocks.push(sectionBlock(`*${title}*`));

	const metaBits: Array<ITextObject> = [];
	if (payload.type) {
		metaBits.push(markdown(String(payload.type)));
	}

	if (payload.occurred_at) {
		metaBits.push(markdown(String(payload.occurred_at)));
	}

	if (metaBits.length > 0) {
		blocks.push(contextBlock(metaBits));
	}

	blocks.push(dividerBlock());

	// NOTE: this definition's ISectionBlock has no `fields` property (the
	// two-column section-field layout is not part of this fork's block kit),
	// so the receipt's key/value list is rendered as context-block rows —
	// label column + value column.
	if (Array.isArray(payload.fields)) {
		for (const field of payload.fields) {
			if (field === null || typeof field !== 'object') {
				continue;
			}

			const label = String((field as { label?: unknown }).label ?? 'Field');
			const value = String((field as { value?: unknown }).value ?? '');
			blocks.push(fieldRow(label, value));
		}
	}

	if (payload.type === 'GROUP_ACTIVATED') {
		const ruleHash = typeof payload.rule_hash === 'string' ? payload.rule_hash : '';
		blocks.push(
			sectionBlock(
				`Cryptographic rule proof (SHA-256) — rules are locked${ruleHash ? `:\n\`\`\`${ruleHash}\`\`\`` : '.'}`,
			),
		);
	}

	blocks.push(contextBlock([markdown('Immutable system receipt — generated automatically')]));

	return blocks;
}

/**
 * The API registration handed to `IConfigurationExtend.provideApi`:
 * one public, unsecured endpoint — every request is HMAC-verified in the
 * handler (contract §4.2).
 */
export function createReceiptsApi(app: IApp): IApi {
	return {
		visibility: ApiVisibility.PUBLIC,
		security: ApiSecurity.UNSECURE,
		endpoints: [new ReceiptsApi(app)],
	};
}
