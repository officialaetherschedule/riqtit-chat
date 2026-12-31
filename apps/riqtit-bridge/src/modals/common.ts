import type { IUIKitSurface } from '@riqtit/apps-engine/definition/uikit/IUIKitSurface';
import type { IUIKitSurfaceViewParam } from '@riqtit/apps-engine/definition/accessors/IUIController';

/**
 * Shared modal plumbing.
 *
 * Convention used by every modal this app builds: each input block's
 * `blockId` and its element's `actionId` are the same stable string, so the
 * submitted view state (`view.state[blockId][actionId]`, see
 * packages/ui-kit/src/interactions/UserInteraction.ts) can be read and
 * field-level errors (`viewErrorResponse` errors are keyed by blockId) can be
 * addressed deterministically.
 */

export interface ModalMetadata {
	room_id?: string;
}

export function encodeModalMetadata(roomId: string | undefined): string {
	return JSON.stringify({ room_id: roomId });
}

export function decodeModalMetadata(raw: string | undefined): ModalMetadata {
	if (!raw) {
		return {};
	}

	try {
		const parsed: unknown = JSON.parse(raw);
		if (parsed !== null && typeof parsed === 'object') {
			const record = parsed as { room_id?: unknown };
			if (typeof record.room_id === 'string') {
				return { room_id: record.room_id };
			}
		}
	} catch {
		// Malformed private metadata — treat as absent.
	}

	return {};
}

export type ViewState = { [blockId: string]: { [actionId: string]: unknown } };

export function getViewState(view: IUIKitSurface): ViewState {
	const state = view.state as ViewState | undefined;
	return state ?? {};
}

/** Reads the single submitted value of the input block with the given id. */
export function fieldValue(state: ViewState, blockId: string): string | undefined {
	const raw = state[blockId]?.[blockId];
	if (typeof raw === 'string') {
		return raw;
	}

	if (raw === undefined || raw === null) {
		return undefined;
	}

	return String(raw);
}

/** Base shape shared by the modal builders. */
export type ModalView = IUIKitSurfaceViewParam;

/** Parses a GHS amount ("50", "50.00", "50.5") into integer pesewas. */
export function parseAmountToPesewas(input: string | undefined): number | undefined {
	if (!input) {
		return undefined;
	}

	const value = Number.parseFloat(input.trim());
	if (!Number.isFinite(value) || value <= 0) {
		return undefined;
	}

	const pesewas = Math.round(value * 100);
	return pesewas > 0 ? pesewas : undefined;
}

/** Parses an integer within an inclusive range. */
export function parseIntInRange(input: string | undefined, minimum: number, maximum: number): number | undefined {
	if (!input) {
		return undefined;
	}

	const value = Number.parseInt(input.trim(), 10);
	if (!Number.isFinite(value) || value < minimum || value > maximum) {
		return undefined;
	}

	return value;
}

/** Validates a `YYYY-MM-DD` date string and returns it normalized, or undefined. */
export function parseDateOfBirth(input: string | undefined): string | undefined {
	if (!input) {
		return undefined;
	}

	const trimmed = input.trim();
	if (!/^\d{4}-\d{2}-\d{2}$/.test(trimmed)) {
		return undefined;
	}

	const parsed = new Date(`${trimmed}T00:00:00.000Z`);
	if (Number.isNaN(parsed.getTime())) {
		return undefined;
	}

	const [year, month, day] = trimmed.split('-').map((part) => Number.parseInt(part, 10));
	if (parsed.getUTCFullYear() !== year || parsed.getUTCMonth() !== month - 1 || parsed.getUTCDate() !== day) {
		return undefined;
	}

	return trimmed;
}
