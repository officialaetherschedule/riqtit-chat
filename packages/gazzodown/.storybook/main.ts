import { resolve } from 'node:path';

import baseConfig from '@riqtit/storybook-config/main';

export default baseConfig({
	webpackFinal: (config) => {
		// This is only needed because of Riqtit's icon font.
		config.resolve = {
			...config.resolve,
			roots: [...(config.resolve?.roots ?? []), resolve(import.meta.dirname, '../../../apps/meteor/public')],
		};

		return config;
	},
});
