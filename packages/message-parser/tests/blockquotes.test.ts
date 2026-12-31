import { paragraph, plain, quote, bold } from './helpers.js';
import { parse } from '../src/index.js';

test.each([
	[
		`
As Riqtit Bot said:
> meowww
> grr.
`.trim(),
		[paragraph([plain('As Riqtit Bot said:')]), quote([paragraph([plain('meowww')]), paragraph([plain('grr.')])])],
	],
	[
		`
As Riqtit Bot said:
> *meowww*
> grr.
`.trim(),
		[paragraph([plain('As Riqtit Bot said:')]), quote([paragraph([bold([plain('meowww')])]), paragraph([plain('grr.')])])],
	],
	[
		`
As Riqtit Bot said:
>meowww
>grr.
`.trim(),
		[paragraph([plain('As Riqtit Bot said:')]), quote([paragraph([plain('meowww')]), paragraph([plain('grr.')])])],
	],
	[
		`
> meowww
>
> grr.
`.trim(),
		[quote([paragraph([plain('meowww')]), paragraph([plain('')]), paragraph([plain('grr.')])])],
	],
	[
		`
> meowww
> 
> grr.
`.trim(),
		[quote([paragraph([plain('meowww')]), paragraph([plain('')]), paragraph([plain('grr.')])])],
	],
])('parses %p', (input, output) => {
	expect(parse(input)).toEqual(output);
});
