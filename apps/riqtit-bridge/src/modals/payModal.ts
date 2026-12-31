import { UIKitSurfaceType } from '@riqtit/apps-engine/definition/uikit/IUIKitSurface';
import { CALLBACK_PAY } from '../lib/config';
import { buttonElement, inputBlock, plainText, plainTextInput, sectionBlock, staticSelect } from '../lib/blocks';

import { encodeModalMetadata, type ModalView } from './common';

/**
 * Payment modal — collects `POST /bridge/pay-init` fields
 * (INTEGRATION_CONTRACT §4.1). The group/goal id field serves whichever
 * purpose is selected; on submit it is sent as `group_id` for
 * CONTRIBUTION / SECURITY_DEPOSIT and as `goal_id` for GOAL_DEPOSIT.
 */
export function buildPayModal(roomId: string | undefined): ModalView {
	return {
		title: plainText('Make a Payment'),
		type: UIKitSurfaceType.MODAL,
		blocks: [
			sectionBlock('You will receive a personal authorization link (Paystack) to complete the payment.'),
			inputBlock('purpose', 'Purpose', staticSelect('purpose', 'Select an option', [
				{ label: 'Group contribution', value: 'CONTRIBUTION' },
				{ label: 'Security deposit', value: 'SECURITY_DEPOSIT' },
				{ label: 'Personal goal deposit', value: 'GOAL_DEPOSIT' },
			])),
			inputBlock('target_id', 'Group / Goal ID', plainTextInput('target_id', 'Group id (or goal id for goal deposits)')),
			inputBlock('amount', 'Amount (GHS)', plainTextInput('amount', '50.00')),
		],
		close: buttonElement('pay_cancel', 'Cancel'),
		submit: buttonElement('pay_submit', 'Get Payment Link'),
		callback_id: CALLBACK_PAY,
		private_metadata: encodeModalMetadata(roomId),
		clearOnClose: true,
	};
}
