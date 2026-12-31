import { settings } from '../../../settings';
import { RiqtitFile } from '../../media/file';

const RiqtitStore = RiqtitFile.FileSystem;

let path = '/tmp/riqtit-importer';
if (settings.get('ImportFile_FileSystemPath') != null) {
	if (settings.get('ImportFile_FileSystemPath').trim() !== '') {
		path = settings.get('ImportFile_FileSystemPath');
	}
}

export const RiqtitImportFileInstance = new RiqtitStore({
	name: 'import_files',
	absolutePath: path,
});
