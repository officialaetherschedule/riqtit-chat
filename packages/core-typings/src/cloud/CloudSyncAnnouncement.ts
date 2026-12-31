import type { CalloutBlock, ContextBlock, DividerBlock, ImageBlock, SectionBlock } from '@riqtit/ui-kit';

type CloudSyncAnnouncementLayoutBlock = ContextBlock | DividerBlock | ImageBlock | SectionBlock | CalloutBlock;
type CloudSyncAnnouncementLayout = CloudSyncAnnouncementLayoutBlock[];

export interface ICloudSyncAnnouncement {
	viewId: string;
	appId: string;
	blocks: CloudSyncAnnouncementLayout;
}
