import type { FileProp } from '@riqtit/core-typings';
import { Uploads } from '@riqtit/models';

import { joinPath } from '../fileUtils';
import { FileUpload } from '../media/file-upload';

export const copyFileUpload = async (attachmentData: Pick<FileProp, '_id' | 'name'>, assetsPath: string): Promise<void> => {
	const file = await Uploads.findOneById(attachmentData._id);
	if (!file) {
		return;
	}

	await FileUpload.copy(file, joinPath(assetsPath, `${attachmentData._id}-${attachmentData.name}`));
};
