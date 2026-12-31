import { ClientSafeError } from '@riqtit/core-services';
import { Users } from '@riqtit/models';
import { Accounts } from 'meteor/accounts-base';

Accounts.registerLoginHandler('iframe', async (result) => {
	if (!result.iframe) {
		return;
	}

	if (typeof result.token !== 'string') {
		throw new ClientSafeError('error-invalid-arguments', 'Invalid arguments');
	}

	const user = await Users.findOne({
		'services.iframe.token': result.token,
	});

	if (user) {
		return {
			userId: user._id,
		};
	}
});
