import { api } from '@riqtit/core-services';
import type { RequiredField } from '@riqtit/core-typings';
import { CustomSounds } from '@riqtit/models';

import type { ICustomSoundData } from './insertOrUpdateSound';
import { RiqtitFile } from '../../file';
import { RiqtitFileCustomSoundsInstance } from '../startup/custom-sounds';

export const uploadCustomSound = async (
	buffer: Buffer,
	contentType: string,
	soundData: RequiredField<ICustomSoundData, '_id'>,
): Promise<void> => {
	const rs = RiqtitFile.bufferToStream(buffer);

	if (soundData.previousExtension) {
		await RiqtitFileCustomSoundsInstance.deleteFile(`${soundData._id}.${soundData.previousExtension}`);
	}

	return new Promise((resolve, reject) => {
		const ws = RiqtitFileCustomSoundsInstance.createWriteStream(`${soundData._id}.${soundData.extension}`, contentType);

		ws.on('error', (err: Error) => {
			reject(err);
		});

		rs.on('error', (err: Error) => {
			ws.destroy();
			reject(err);
		});

		ws.on('end', () => {
			setTimeout(async () => {
				const sound = await CustomSounds.findOneById(soundData._id);
				if (sound) {
					void api.broadcast('notify.updateCustomSound', { soundData: sound });
				}
			}, 500);
			resolve();
		});

		rs.pipe(ws);
	});
};
