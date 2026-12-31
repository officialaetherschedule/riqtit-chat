import type { LayoutBlock, RichTextBlock } from '@riqtit/ui-kit';

const richText = (text: string): RichTextBlock => ({
	type: 'rich_text',
	elements: [{ type: 'rich_text_section', elements: [{ type: 'text', text }] }],
});

export const taskCard: readonly LayoutBlock[] = [
	{
		type: 'task_card',
		task_id: 'search',
		title: 'Searching the documentation',
		status: 'complete',
		details: richText('Look for the data retention policy'),
		output: richText('Found two pages that describe it'),
		sources: [
			{ type: 'url', url: 'https://github.com/officialaetherschedule/riqtit-chat/tree/main/docs', text: 'Riqtit docs' },
			{ type: 'url', url: 'https://github.com/officialaetherschedule/riqtit-chat', text: 'riqtit' },
		],
	},
];

export const plan: readonly LayoutBlock[] = [
	{
		type: 'plan',
		title: 'Deployment checklist',
		tasks: [
			{ task_id: 'build', title: 'Built the container image', status: 'complete', output: richText('Image tagged v2.4.1') },
			{ task_id: 'migrate', title: 'Running database migrations', status: 'in_progress' },
			{ task_id: 'rollout', title: 'Rolling out to production', status: 'pending' },
			{ task_id: 'smoke', title: 'Smoke tests', status: 'error', output: richText('Login check timed out') },
		],
	},
];
