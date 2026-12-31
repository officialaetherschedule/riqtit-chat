// Riqtit CE: no-op stub replacing Rocket.Chat EE module "ee/lib/misc/determineFileType"
const EXTENSION_MIME_TYPES: Record<string, string> = {
	bmp: 'image/bmp',
	csv: 'text/csv',
	doc: 'application/msword',
	docx: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
	gif: 'image/gif',
	ico: 'image/vnd.microsoft.icon',
	jpeg: 'image/jpeg',
	jpg: 'image/jpeg',
	json: 'application/json',
	mov: 'video/quicktime',
	mp3: 'audio/mpeg',
	mp4: 'video/mp4',
	ogg: 'audio/ogg',
	otf: 'font/otf',
	pdf: 'application/pdf',
	png: 'image/png',
	ppt: 'application/vnd.ms-powerpoint',
	pptx: 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
	svg: 'image/svg+xml',
	tif: 'image/tiff',
	tiff: 'image/tiff',
	txt: 'text/plain',
	webm: 'video/webm',
	webp: 'image/webp',
	wav: 'audio/wav',
	woff: 'font/woff',
	woff2: 'font/woff2',
	xls: 'application/vnd.ms-excel',
	xlsx: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
	zip: 'application/zip',
};

export function determineFileType(_buffer: Buffer, fileName: string): string {
	const extension = fileName.split('.').pop()?.toLowerCase();

	return (extension && EXTENSION_MIME_TYPES[extension]) || 'application/octet-stream';
}
