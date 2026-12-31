/**
 * Type stubs for @riqtit/federation-sdk.
 *
 * The real federation SDK is proprietary and is not shipped with the
 * Community Edition tree; only these declarations (consumed by
 * packages/core-services type imports) are provided. No runtime module is
 * included — nothing in this tree loads the SDK at runtime.
 */

export type EventID = string;

/** A Matrix PDU (persisted federation unit event). */
export type PduEvent = {
	type: string;
	sender: string;
	origin_server_ts: number;
	content: Record<string, unknown>;
	event_id?: EventID;
	[key: string]: unknown;
};

/** A PDU narrowed to a specific Matrix event type. */
export type PduForType<T extends string = string> = PduEvent & { type: T };

/** Persisted storage record for a previously seen federation event. */
export type EventStore = {
	event_id: EventID;
	type: string;
	sender: string;
	origin_server_ts: number;
	content: Record<string, unknown>;
	[key: string]: unknown;
};
