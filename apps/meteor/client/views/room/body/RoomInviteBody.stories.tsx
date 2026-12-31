import type { Meta, StoryObj } from '@storybook/react';
import { action } from 'storybook/actions';

import RoomInvite from './RoomInviteBody';

const meta = {
	component: RoomInvite,
	parameters: {
		layout: 'centered',
	},
	args: {
		onAccept: action('onAccept'),
		onReject: action('onReject'),
	},
} satisfies Meta<typeof RoomInvite>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {
	args: {
		inviter: {
			username: 'riqtit.bot',
			name: 'Riqtit Bot',
			_id: 'riqtit.bot',
		},
	},
};

export const WithInfoLink: Story = {
	args: {
		infoLink: {
			label: 'Learn more',
			href: 'https://github.com/officialaetherschedule/riqtit-chat',
		},
		inviter: {
			username: 'riqtit.bot',
			name: 'Riqtit Bot',
			_id: 'riqtit.bot',
		},
	},
};

export const Loading: Story = {
	args: {
		isLoading: true,
		inviter: {
			username: 'riqtit.bot',
			name: 'Riqtit Bot',
			_id: 'riqtit.bot',
		},
	},
};
