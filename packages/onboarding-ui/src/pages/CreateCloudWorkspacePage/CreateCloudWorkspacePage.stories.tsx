import type { StoryFn, Meta } from '@storybook/react-webpack5';

import CreateCloudWorkspacePage from './CreateCloudWorkspacePage';

export default {
	title: 'pages/CreateCloudWorkspacePage',
	component: CreateCloudWorkspacePage,
	parameters: {
		actions: { argTypesRegex: '^on.*' },
		layout: 'fullscreen',
	},
	args: {
		serverRegionOptions: [
			['us', 'US'],
			['br', 'BR'],
		],
		languageOptions: [
			['en', 'English'],
			['pt', 'Português'],
		],
		domain: 'riqtit',
		validateUrl: async (url) => (url === 'riqtit' ? 'invalid url' : true),
		validateEmail: async (email) => (email === 'riqtit@riqtit.chat' ? 'invalid email' : true),
	},
} satisfies Meta<typeof CreateCloudWorkspacePage>;

export const _CreateCloudWorkspacePage: StoryFn<typeof CreateCloudWorkspacePage> = (args) => <CreateCloudWorkspacePage {...args} />;
_CreateCloudWorkspacePage.storyName = 'CreateCloudWorkspacePage';
