import { BaseModelMock } from './BaseModel.mock';

export class UsersMock extends BaseModelMock {
	data = {
		'riqtit.bot': {
			_id: 'riqtit.bot',
			createdAt: new Date('2019-03-27T20:51:36.821Z'),
			avatarOrigin: 'local',
			name: 'Riqtit Bot',
			username: 'riqtit.bot',
			status: 'online',
			statusDefault: 'online',
			utcOffset: 0,
			active: true,
			type: 'bot',
			_updatedAt: new Date('2019-03-30T01:11:50.496Z'),
			roles: ['bot'],
		},
	};

	static convertedData = {
		'riqtit.bot': {
			id: 'riqtit.bot',
			username: 'riqtit.bot',
			emails: [
				{
					address: 'riqtit.bot@riqtit.chat',
					verified: true,
				},
			],
			type: 'bot',
			isEnabled: true,
			name: 'Riqtit Bot',
			roles: ['bot'],
			status: 'online',
			statusConnection: 'online',
			utcOffset: 0,
			createdAt: new Date(),
			updatedAt: new Date(),
			lastLoginAt: undefined,
		},
	};
}
