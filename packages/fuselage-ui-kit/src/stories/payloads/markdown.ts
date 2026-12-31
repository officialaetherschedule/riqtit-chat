import type * as UiKit from '@riqtit/ui-kit';

export const markdown: readonly UiKit.LayoutBlock[] = [
	{
		type: 'markdown',
		text: '**Release notes**\n\n- Faster search\n- New `markdown` block\n\nSee the [docs](https://github.com/officialaetherschedule/riqtit-chat/tree/main/docs) for details.',
	},
] as const;
