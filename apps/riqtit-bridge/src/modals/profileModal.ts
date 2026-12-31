import type { IUser } from '@riqtit/apps-engine/definition/users/IUser';
import { UIKitSurfaceType } from '@riqtit/apps-engine/definition/uikit/IUIKitSurface';

import { CALLBACK_PROFILE } from '../lib/config';
import { buttonElement, inputBlock, plainText, plainTextInput, sectionBlock, staticSelect } from '../lib/blocks';

import { encodeModalMetadata, type ModalView } from './common';

/**
 * "Complete Your Riqtit Profile" modal — the fields required by
 * INTEGRATION_CONTRACT §7 before any financial endpoint can be used.
 */
export function buildProfileModal(user: IUser, roomId: string | undefined): ModalView {
	return {
		title: plainText('Complete Your Riqtit Profile'),
		type: UIKitSurfaceType.MODAL,
		blocks: [
			sectionBlock('A few details are required before you can save with Riqtit. You must be at least 18 years old.'),
			inputBlock('full_name', 'Full name', plainTextInput('full_name', 'e.g. Ama Mensah', { initialValue: user.name || undefined })),
			inputBlock('date_of_birth', 'Date of birth (YYYY-MM-DD)', plainTextInput('date_of_birth', '1995-04-12')),
			inputBlock('gender', 'Gender', staticSelect('gender', 'Select an option', [
				{ label: 'Male', value: 'MALE' },
				{ label: 'Female', value: 'FEMALE' },
				{ label: 'Prefer not to say', value: 'PREFER_NOT_TO_SAY' },
			])),
			inputBlock('country_code', 'Country code (ISO 3166-1 alpha-2)', plainTextInput('country_code', 'GH')),
			inputBlock('phone_e164', 'Mobile number (E.164)', plainTextInput('phone_e164', '+233201234567')),
			inputBlock('city_region', 'City / region', plainTextInput('city_region', 'Accra'), true),
		],
		close: buttonElement('profile_cancel', 'Cancel'),
		submit: buttonElement('profile_submit', 'Save Profile'),
		callback_id: CALLBACK_PROFILE,
		private_metadata: encodeModalMetadata(roomId),
		clearOnClose: true,
	};
}
