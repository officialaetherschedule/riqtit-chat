// Riqtit CE: no-op stub replacing Riqtit EE module "ee/server/settings/turnServersSchema"
export const turnServersSchema = {
	type: 'array',
	items: {
		type: 'object',
		properties: {
			urls: { type: ['string', 'array'], items: { type: 'string' } },
			username: { type: 'string' },
			credential: { type: 'string' },
		},
		required: ['urls'],
	},
};
