import { mockAppRoot } from '@riqtit/mock-providers';
import { appRootDecorator, languageGlobalTypes, languageInitialGlobals } from '@riqtit/storybook-config/app-root';
import { parameters, decorators } from '@riqtit/storybook-config/preview';
import type { Preview } from '@storybook/react';

const preview: Preview = {
	parameters: {
		...parameters,
	},
	decorators: [...decorators, appRootDecorator(mockAppRoot)],
	globalTypes: languageGlobalTypes,
	initialGlobals: languageInitialGlobals,
};

export default preview;
