import { UIKitSurfaceType } from '@riqtit/apps-engine/definition/uikit/IUIKitSurface';
import { CALLBACK_CREATE_GROUP } from '../lib/config';
import { buttonElement, inputBlock, plainText, plainTextInput, sectionBlock, staticSelect } from '../lib/blocks';

import { encodeModalMetadata, type ModalView } from './common';

/**
 * Group-creation modal — collects the fields of
 * `POST /bridge/create-group` (INTEGRATION_CONTRACT §4.1).
 */
export function buildCreateGroupModal(roomId: string | undefined): ModalView {
	return {
		title: plainText('Create a Savings Group'),
		type: UIKitSurfaceType.MODAL,
		blocks: [
			sectionBlock('You become the owner and take slot 1. A security deposit invoice is issued once the group is created (state DRAFT).'),
			inputBlock('name', 'Group name', plainTextInput('name', 'e.g. Adenta Market Traders')),
			inputBlock('visibility', 'Visibility', staticSelect('visibility', 'Select an option', [
				{ label: 'Public — listed for anyone to join', value: 'PUBLIC' },
				{ label: 'Private — invite only', value: 'PRIVATE' },
			])),
			inputBlock('contribution_amount', 'Contribution amount (GHS)', plainTextInput('contribution_amount', '50.00')),
			inputBlock('cadence_days', 'Contribution cadence (days)', plainTextInput('cadence_days', '30')),
			inputBlock('deposit_policy', 'Security deposit policy', staticSelect('deposit_policy', 'Select an option', [
				{ label: 'Dynamic — scaled by slot (early 2.5x / middle 1.5x / late 1x)', value: 'DYNAMIC_SCALED' },
				{ label: 'Flat — 1x for everyone (private groups only)', value: 'FLAT_1X' },
			], 'DYNAMIC_SCALED')),
			inputBlock('target_members', 'Target members', plainTextInput('target_members', '5')),
		],
		close: buttonElement('create_group_cancel', 'Cancel'),
		submit: buttonElement('create_group_submit', 'Create Group'),
		callback_id: CALLBACK_CREATE_GROUP,
		private_metadata: encodeModalMetadata(roomId),
		clearOnClose: true,
	};
}
