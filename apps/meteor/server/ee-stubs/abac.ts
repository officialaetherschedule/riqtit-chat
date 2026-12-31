// Riqtit CE: no-op stub replacing Rocket.Chat EE module "@rocket.chat/abac"
import { ClientSafeError } from '@rocket.chat/core-services';

export enum AbacErrorCode {
	NotEnabled = 'abac-not-enabled',
	InvalidAttributes = 'abac-invalid-attributes',
	InvalidAttributeValues = 'abac-invalid-attribute-values',
	AttributesPrivateRoomsOnly = 'abac-attributes-private-rooms-only',
	AttributesRoomConversion = 'abac-attributes-room-conversion',
	AttributesOwnerMustBeCaller = 'abac-attributes-owner-must-be-caller',
	RoomLocked = 'abac-room-locked',
	DecisionUnavailable = 'abac-decision-unavailable',
	PublicRoomCreationBlocked = 'abac-public-room-creation-blocked',
	AttributesRequired = 'abac-attributes-required',
}

export class AbacContractError extends ClientSafeError {
	public readonly code: AbacErrorCode;

	public constructor(code: AbacErrorCode, options?: { cause?: unknown }) {
		super(code, undefined, options);
		this.name = 'AbacContractError';
		this.code = code;
	}
}
