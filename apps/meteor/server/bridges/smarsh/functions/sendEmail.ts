// Expects the following details:
// {
// 	body: '<table>',
// 	subject: 'Riqtit, 17 Users, 24 Messages, 1 File, 799504 Minutes, in #random',
//  files: ['i3nc9l3mn']
// }
import { Uploads } from '@riqtit/models';

import * as Mailer from '../../../lib/notifications/email/api';
import { settings } from '../../../settings';
import { UploadFS } from '../../../ufs';

export const sendEmail = async (data: { files: string[]; subject: string; body: string }) => {
	const attachments = [];

	for (const fileId of data.files) {
		const file = await Uploads.findOneById(fileId);
		if (file?.store === 'riqtit_uploads' || file?.store === 'fileSystem') {
			const rs = await UploadFS.getStore(file.store).getReadStream(fileId, file);
			attachments.push({
				filename: file.name,
				streamSource: rs,
			});
		}
	}

	await Mailer.sendNoWrap({
		to: settings.get('Smarsh_Email'),
		from: settings.get('From_Email'),
		subject: data.subject,
		html: data.body,
	});
};
