import type { VideoAttachmentProps } from '@riqtit/core-typings';
import { Box, MessageBlock, MessageGenericPreview } from '@riqtit/fuselage';
import { useMediaUrl } from '@riqtit/ui-contexts';
import { useMemo } from 'react';

import { useReloadOnError } from './hooks/useReloadOnError';
import { userAgentMIMETypeFallback } from '../../../../../lib/utils/userAgentMIMETypeFallback';
import MarkdownText from '../../../../MarkdownText';
import MessageCollapsible from '../../../MessageCollapsible';
import MessageContentBody from '../../../MessageContentBody';

const VideoAttachment = ({
	title,
	video_url: url,
	video_type: type,
	video_size: size,
	description,
	descriptionMd,
	title_link: link,
	title_link_download: hasDownload,
	collapsed,
}: VideoAttachmentProps) => {
	const getURL = useMediaUrl();
	const src = useMemo(() => getURL(url), [getURL, url]);
	const { mediaRef } = useReloadOnError(src, 'video');

	return (
		<>
			{descriptionMd ? <MessageContentBody md={descriptionMd} /> : <MarkdownText parseEmoji content={description} />}
			<MessageCollapsible title={title} hasDownload={hasDownload} link={getURL(link || url)} size={size} isCollapsed={collapsed}>
				<MessageBlock fixedWidth>
					<MessageGenericPreview>
						<Box is='video' controls preload='metadata' ref={mediaRef} position='relative'>
							<source src={getURL(url)} type={userAgentMIMETypeFallback(type)} />
						</Box>
					</MessageGenericPreview>
				</MessageBlock>
			</MessageCollapsible>
		</>
	);
};

export default VideoAttachment;
