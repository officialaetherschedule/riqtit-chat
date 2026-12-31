import type { IRoom } from '@riqtit/core-typings';
import type { Keys as IconName } from '@riqtit/icons';
import type { TranslationKey } from '@riqtit/ui-contexts';

export type QuickActionsActionOptions = Array<{
	id: string;
	label: TranslationKey;
	enabled?: boolean;
	validate?: (room: IRoom) => { value: boolean; tooltip: TranslationKey };
}>;

export type QuickActionsActionConfig = {
	id: string;
	icon: IconName;
	title: TranslationKey;
	order?: number;
	featured?: boolean;
	action?: (id?: QuickActionsActionConfig['id']) => void;
	groups: Array<'live'>;
	color?: 'danger';
	options?: QuickActionsActionOptions;
};

export enum QuickActionsEnum {
	MoveQueue = 'riqtit-move-to-queue',
	ChatForward = 'riqtit-forward',
	Transcript = 'riqtit-transcript',
	TranscriptEmail = 'riqtit-transcript-email',
	TranscriptPDF = 'riqtit-transcript-pdf',
	CloseChat = 'riqtit-close-chat',
	OnHoldChat = 'riqtit-on-hold-chat',
}
