import { mockAppRoot } from '@riqtit/mock-providers';
import { appRootDecorator, languageGlobalTypes, languageInitialGlobals } from '@riqtit/storybook-config/app-root';
import { parameters, decorators } from '@riqtit/storybook-config/preview';
import type { Preview } from '@storybook/react';

import { RiqtitDecorator } from './decorators';

import '../client/styles/main.css';
import 'highlight.js/styles/github.css';

const preview: Preview = {
	parameters: {
		...parameters,
	},
	decorators: [...decorators, RiqtitDecorator, appRootDecorator(mockAppRoot)],
	globalTypes: languageGlobalTypes,
	initialGlobals: languageInitialGlobals,
	tags: ['autodocs'],
};

export default preview;
