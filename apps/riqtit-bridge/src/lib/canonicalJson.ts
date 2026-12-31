/**
 * Canonical JSON re-serialization of an already-parsed HTTP body.
 *
 * The savings service signs the *raw* request bytes it sends to the bridge's
 * receipts endpoint (a compact JSON document produced by Python's
 * `json.dumps(..., separators=(",", ":"))`). The chat host, however, runs
 * `bodyParser.json()` before the app sees the request, so `IApiRequest.content`
 * arrives as a parsed object and the raw bytes are not exposed by the
 * definition. To verify the HMAC we therefore re-serialize the parsed content
 * and try each canonical form:
 *
 *   1. `JSON.stringify(content)` — byte-identical for any payload containing
 *      only ASCII strings, integers and nulls (all receipt payloads do).
 *   2. The same output with non-ASCII code points escaped as `\uXXXX`
 *      (lowercase, surrogate pairs for astral characters) — matching Python's
 *      default `ensure_ascii=True` behaviour, which covers payloads whose
 *      field values contain non-ASCII text.
 *
 * NOTE: this is a deliberate adaptation to the definition — `IApiRequest`
 * offers no raw-body access. See `src/api/ReceiptsApi.ts`.
 */

function escapeNonAscii(value: string): string {
	return value.replace(/[\u007f-\uffff]/g, (character) => {
		const codePoint = character.codePointAt(0);
		if (codePoint === undefined) {
			return character;
		}

		if (codePoint > 0xffff) {
			const high = Math.floor((codePoint - 0x10000) / 0x400) + 0xd800;
			const low = ((codePoint - 0x10000) % 0x400) + 0xdc00;
			return `\\u${high.toString(16).padStart(4, '0')}\\u${low.toString(16).padStart(4, '0')}`;
		}

		return `\\u${codePoint.toString(16).padStart(4, '0')}`;
	});
}

/**
 * Returns every byte-serialization the signed raw body could plausibly be,
 * given the (possibly already parsed) request content.
 */
export function canonicalJsonCandidates(content: unknown): Array<string> {
	if (typeof content === 'string') {
		return [content];
	}

	if (content === undefined || content === null) {
		return [''];
	}

	const asJavaScriptJson = JSON.stringify(content);
	if (asJavaScriptJson === undefined) {
		return [];
	}

	return [asJavaScriptJson, escapeNonAscii(asJavaScriptJson)];
}
