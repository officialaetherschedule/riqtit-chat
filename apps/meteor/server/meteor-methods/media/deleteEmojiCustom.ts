import { api, ClientSafeError } from '@riqtit/core-services';
import type { ICustomEmojiDescriptor } from '@riqtit/core-typings';
import { EmojiCustom } from '@riqtit/models';

import { hasPermissionAsync } from '../../lib/authorization/hasPermission';
import { RiqtitFileEmojiCustomInstance } from '../../lib/media/emoji-custom/startup/emoji-custom';

export const deleteEmojiCustom = async (userId: string, emojiID: ICustomEmojiDescriptor['_id']): Promise<boolean> => {
	if (!(await hasPermissionAsync(userId, 'manage-emoji'))) {
		throw new ClientSafeError('not_authorized');
	}

	const emoji = await EmojiCustom.findOneById(emojiID);
	if (emoji == null) {
		throw new ClientSafeError('Custom_Emoji_Error_Invalid_Emoji', 'Invalid emoji', {
			method: 'deleteEmojiCustom',
		});
	}

	await RiqtitFileEmojiCustomInstance.deleteFile(encodeURIComponent(`${emoji.name}.${emoji.extension}`));
	await EmojiCustom.removeById(emojiID);
	void api.broadcast('emoji.deleteCustom', emoji);

	return true;
};
