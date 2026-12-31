import type { IHttp } from '@riqtit/apps-engine/definition/accessors/IHttp';
import type { IModify } from '@riqtit/apps-engine/definition/accessors/IModify';
import type { IRead } from '@riqtit/apps-engine/definition/accessors/IRead';
import type { IUIKitResponse } from '@riqtit/apps-engine/definition/uikit/IUIKitInteractionType';
import type { UIKitViewSubmitInteractionContext } from '@riqtit/apps-engine/definition/uikit/UIKitInteractionContext';

import { contextBlock, fieldRow, markdown, sectionBlock, buttonElement } from '../lib/blocks';
import type { Block } from '../lib/blocks';
import { ButtonStyle } from '@riqtit/apps-engine/definition/uikit/blocks/Elements';
import { CALLBACK_CREATE_GROUP, CALLBACK_PAY, CALLBACK_PROFILE } from '../lib/config';
import { formatPesewas } from '../lib/format';
import { deliverPersonalMessage, sendAppCard } from '../lib/messaging';
import {
	areSettingsConfigured,
	describeServiceError,
	extractErrorCode,
	fetchStatus,
	parseJsonResponse,
	readBridgeSettings,
	signedFetch,
} from '../lib/service';
import { buildStatusCard } from '../lib/statusCard';

import { decodeModalMetadata, fieldValue, getViewState, parseAmountToPesewas, parseDateOfBirth, parseIntInRange } from './common';

/**
 * UIKit modal submit handlers. The App class routes here by `callback_id`.
 *
 * Conventions:
 *  - client-side field problems are reported with `viewErrorResponse`
 *    (field-level errors, the modal stays open);
 *  - service-side problems that cannot be pinned on a field close the modal
 *    and are explained in a message delivered to the user.
 */

type SubmitContext = UIKitViewSubmitInteractionContext;

function viewErrors(context: SubmitContext, viewId: string, errors: Record<string, string>): IUIKitResponse {
	return context.getInteractionResponder().viewErrorResponse({ viewId, errors });
}

function closeSilently(context: SubmitContext): IUIKitResponse {
	return context.getInteractionResponder().successResponse();
}

async function deliverFailure(
	context: SubmitContext,
	read: IRead,
	modify: IModify,
	message: string,
	roomId: string | undefined,
): Promise<void> {
	const { user } = context.getInteractionData();
	const room = roomId ? await read.getRoomReader().getById(roomId) : undefined;
	const blocks: Array<Block> = [sectionBlock(`*Riqtit Savings:* ${message}`)];
	await deliverPersonalMessage(modify, read, user, blocks, `Riqtit Savings: ${message}`, room ?? undefined);
}

async function requireSettings(context: SubmitContext, read: IRead, modify: IModify, roomId: string | undefined): Promise<boolean> {
	const settings = await readBridgeSettings(read);
	if (areSettingsConfigured(settings)) {
		return true;
	}

	await deliverFailure(context, read, modify, 'the app is missing its Service URL or Webhook Secret setting — ask an administrator to configure it.', roomId);
	return false;
}

export async function handleProfileSubmit(context: SubmitContext, read: IRead, http: IHttp, modify: IModify): Promise<IUIKitResponse> {
	const { view, user } = context.getInteractionData();
	const state = getViewState(view);
	const roomId = decodeModalMetadata(view.private_metadata).room_id;

	const errors: Record<string, string> = {};

	const fullName = fieldValue(state, 'full_name')?.trim() ?? '';
	if (fullName.length < 2 || fullName.length > 120) {
		errors.full_name = 'Enter your full name (2-120 characters).';
	}

	const dateOfBirth = parseDateOfBirth(fieldValue(state, 'date_of_birth'));
	if (!dateOfBirth) {
		errors.date_of_birth = 'Enter a valid date of birth as YYYY-MM-DD.';
	}

	const gender = fieldValue(state, 'gender') ?? '';
	if (!['MALE', 'FEMALE', 'PREFER_NOT_TO_SAY'].includes(gender)) {
		errors.gender = 'Select a gender option.';
	}

	const countryCode = fieldValue(state, 'country_code')?.trim().toUpperCase() ?? '';
	if (!/^[A-Z]{2}$/.test(countryCode)) {
		errors.country_code = 'Enter a two-letter ISO country code, e.g. GH.';
	}

	const phoneE164 = fieldValue(state, 'phone_e164')?.trim() ?? '';
	if (!/^\+[1-9]\d{6,14}$/.test(phoneE164)) {
		errors.phone_e164 = 'Enter a valid E.164 mobile number, e.g. +233201234567.';
	}

	const cityRegion = fieldValue(state, 'city_region')?.trim();

	if (Object.keys(errors).length > 0) {
		return viewErrors(context, view.id, errors);
	}

	if (!(await requireSettings(context, read, modify, roomId))) {
		return closeSilently(context);
	}

	const settings = await readBridgeSettings(read);
	const response = await signedFetch(http, 'POST', `${settings.serviceUrl}/bridge/complete-profile`, settings.webhookSecret, {
		userId: user.id,
		body: {
			chat_user_id: user.id,
			full_name: fullName,
			date_of_birth: dateOfBirth,
			gender,
			country_code: countryCode,
			phone_e164: phoneE164,
			...(cityRegion ? { city_region: cityRegion } : {}),
		},
	});

	if (response.statusCode !== 200) {
		const payload: unknown = parseJsonResponse(response);
		const code = extractErrorCode(payload);

		if (code === 'ERR_UNDERAGE_USER_FORBIDDEN') {
			return viewErrors(context, view.id, { date_of_birth: 'You must be at least 18 years old to use Riqtit Savings.' });
		}

		if (code === 'ERR_INVALID_GENDER') {
			return viewErrors(context, view.id, { gender: 'The selected gender is not valid.' });
		}

		if (code === 'ERR_INVALID_PHONE') {
			return viewErrors(context, view.id, { phone_e164: 'The savings service rejected this phone number.' });
		}

		await deliverFailure(context, read, modify, describeServiceError(response.statusCode, payload), roomId);
		return closeSilently(context);
	}

	// Profile saved — re-check status and send the confirmation + status card.
	const { payload } = await fetchStatus(http, settings, user.id);
	const room = roomId ? await read.getRoomReader().getById(roomId) : undefined;
	const blocks: Array<Block> = [
		sectionBlock('*Profile completed* — you are ready to save with Riqtit.'),
		...buildStatusCard(payload ?? {}),
	];

	await deliverPersonalMessage(modify, read, user, blocks, 'Your Riqtit Savings profile is complete. Here is your current status.', room ?? undefined);
	return closeSilently(context);
}

export async function handleCreateGroupSubmit(context: SubmitContext, read: IRead, http: IHttp, modify: IModify): Promise<IUIKitResponse> {
	const { view, user } = context.getInteractionData();
	const state = getViewState(view);
	const roomId = decodeModalMetadata(view.private_metadata).room_id;

	const errors: Record<string, string> = {};

	const name = fieldValue(state, 'name')?.trim() ?? '';
	if (name.length < 3 || name.length > 100) {
		errors.name = 'Enter a group name (3-100 characters).';
	}

	const visibility = fieldValue(state, 'visibility') ?? '';
	if (!['PUBLIC', 'PRIVATE'].includes(visibility)) {
		errors.visibility = 'Select the group visibility.';
	}

	const contributionPesewas = parseAmountToPesewas(fieldValue(state, 'contribution_amount'));
	if (!contributionPesewas) {
		errors.contribution_amount = 'Enter the contribution amount in GHS, e.g. 50.00.';
	}

	const cadenceDays = parseIntInRange(fieldValue(state, 'cadence_days'), 1, 365);
	if (!cadenceDays) {
		errors.cadence_days = 'Enter the contribution cadence in days (1-365).';
	}

	const depositPolicy = fieldValue(state, 'deposit_policy') ?? 'DYNAMIC_SCALED';
	if (!['DYNAMIC_SCALED', 'FLAT_1X'].includes(depositPolicy)) {
		errors.deposit_policy = 'Select a security deposit policy.';
	}

	const targetMembers = parseIntInRange(fieldValue(state, 'target_members'), 2, 100);
	if (!targetMembers) {
		errors.target_members = 'Enter the target number of members (2-100).';
	}

	if (Object.keys(errors).length > 0) {
		return viewErrors(context, view.id, errors);
	}

	if (!(await requireSettings(context, read, modify, roomId))) {
		return closeSilently(context);
	}

	const settings = await readBridgeSettings(read);
	const response = await signedFetch(http, 'POST', `${settings.serviceUrl}/bridge/create-group`, settings.webhookSecret, {
		userId: user.id,
		body: {
			chat_user_id: user.id,
			name,
			visibility,
			contribution_amount_pesewas: contributionPesewas,
			cadence_days: cadenceDays,
			deposit_policy: depositPolicy,
			target_members: targetMembers,
			room_id: roomId ?? null,
		},
	});

	const payload: unknown = parseJsonResponse(response);

	if (response.statusCode !== 201) {
		await deliverFailure(context, read, modify, describeServiceError(response.statusCode, payload), roomId);
		return closeSilently(context);
	}

	const created = (payload ?? {}) as {
		group_id?: string;
		state?: string;
		slot_number?: number;
		security_deposit_pesewas?: number;
	};

	// Receipt-style confirmation, posted in the room the command ran in.
	const blocks: Array<Block> = [
		sectionBlock(`*Group "${name}" created* — state ${created.state ?? 'DRAFT'}`),
		fieldRow('Group ID', created.group_id ?? 'unknown'),
		fieldRow('Your slot', String(created.slot_number ?? '1')),
		fieldRow('Security deposit', formatPesewas(created.security_deposit_pesewas)),
		sectionBlock('Share this room with prospective members. Once every slot is taken, the group owner activates the rules and funding locks.'),
	];

	const room = roomId ? await read.getRoomReader().getById(roomId) : undefined;
	if (room) {
		await sendAppCard(modify, read, room, blocks, `Group "${name}" created`);
	} else {
		await deliverPersonalMessage(modify, read, user, blocks, `Group "${name}" created`, undefined);
	}

	return closeSilently(context);
}

const PURPOSE_LABELS: Record<string, string> = {
	CONTRIBUTION: 'Group contribution',
	SECURITY_DEPOSIT: 'Security deposit',
	GOAL_DEPOSIT: 'Personal goal deposit',
};

export async function handlePaySubmit(context: SubmitContext, read: IRead, http: IHttp, modify: IModify): Promise<IUIKitResponse> {
	const { view, user } = context.getInteractionData();
	const state = getViewState(view);
	const roomId = decodeModalMetadata(view.private_metadata).room_id;

	const errors: Record<string, string> = {};

	const purpose = fieldValue(state, 'purpose') ?? '';
	if (!['CONTRIBUTION', 'SECURITY_DEPOSIT', 'GOAL_DEPOSIT'].includes(purpose)) {
		errors.purpose = 'Select a payment purpose.';
	}

	const targetId = fieldValue(state, 'target_id')?.trim() ?? '';
	if (!targetId) {
		errors.target_id = 'Enter the group id (or goal id for goal deposits).';
	}

	const amountPesewas = parseAmountToPesewas(fieldValue(state, 'amount'));
	if (!amountPesewas) {
		errors.amount = 'Enter the amount in GHS, e.g. 50.00.';
	}

	if (Object.keys(errors).length > 0) {
		return viewErrors(context, view.id, errors);
	}

	if (!(await requireSettings(context, read, modify, roomId))) {
		return closeSilently(context);
	}

	const settings = await readBridgeSettings(read);
	const response = await signedFetch(http, 'POST', `${settings.serviceUrl}/bridge/pay-init`, settings.webhookSecret, {
		userId: user.id,
		body: {
			chat_user_id: user.id,
			purpose,
			amount_pesewas: amountPesewas,
			...(purpose === 'GOAL_DEPOSIT' ? { goal_id: targetId } : { group_id: targetId }),
		},
	});

	const payload: unknown = parseJsonResponse(response);

	if (response.statusCode !== 200) {
		await deliverFailure(context, read, modify, describeServiceError(response.statusCode, payload), roomId);
		return closeSilently(context);
	}

	const payment = (payload ?? {}) as { authorization_url?: string; reference?: string; access_code?: string };
	const authorizationUrl = payment.authorization_url ?? '';

	const blocks: Array<Block> = [
		sectionBlock(
			`*Riqtit Savings payment* — ${PURPOSE_LABELS[purpose] ?? purpose}\nAmount: ${formatPesewas(amountPesewas)}${payment.reference ? `\nReference: \`${payment.reference}\`` : ''}`,
		),
	];

	if (authorizationUrl) {
		blocks.push(
			sectionBlock('Open the link below to authorize the payment:', {
				accessory: buttonElement('pay_open', 'Complete Payment', { url: authorizationUrl, style: ButtonStyle.PRIMARY, value: payment.reference ?? '' }),
			}),
		);
		blocks.push(contextBlock([markdown(`<${authorizationUrl}|Complete payment> — ${authorizationUrl}`)]));
	} else {
		blocks.push(contextBlock([markdown('The savings service did not return an authorization link. Please try again.')]));
	}

	const room = roomId ? await read.getRoomReader().getById(roomId) : undefined;
	await deliverPersonalMessage(
		modify,
		read,
		user,
		blocks,
		`Complete your Riqtit Savings payment: ${authorizationUrl}`,
		room ?? undefined,
	);

	return closeSilently(context);
}

/** Routes a modal submission to its handler by `callback_id`. */
export async function handleViewSubmit(context: SubmitContext, read: IRead, http: IHttp, modify: IModify): Promise<IUIKitResponse> {
	const { view } = context.getInteractionData();

	switch (view.callback_id) {
		case CALLBACK_PROFILE:
			return handleProfileSubmit(context, read, http, modify);
		case CALLBACK_CREATE_GROUP:
			return handleCreateGroupSubmit(context, read, http, modify);
		case CALLBACK_PAY:
			return handlePaySubmit(context, read, http, modify);
		default:
			return closeSilently(context);
	}
}
