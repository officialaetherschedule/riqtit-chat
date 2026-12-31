import { it } from '@jest/globals';

import { normalizeUrl } from './normalizeUrl';

it.each([
	['https://github.com/officialaetherschedule/riqtit-chat', 'https://github.com/officialaetherschedule/riqtit-chat'],
	['//riqtit', 'https://github.com/officialaetherschedule/riqtit-chat'],
	['riqtit', 'https://github.com/officialaetherschedule/riqtit-chat'],
	['riqtit@riqtit.chat', 'mailto:riqtit@riqtit.chat'],
	['plain_text', undefined],
])('should normalize %o as %o', (input, output) => {
	expect(normalizeUrl(input)).toBe(output);
});
