import { image, paragraph, plain } from './helpers.js';
import { parse } from '../src/index.js';

test.each([
	[
		'![image](https://github.com/officialaetherschedule/riqtit-chat/assets/img/header/logo.svg)',
		[paragraph([image('https://github.com/officialaetherschedule/riqtit-chat/assets/img/header/logo.svg', plain('image'))])],
	],
	['![](https://github.com/officialaetherschedule/riqtit-chat/assets/img/header/logo.svg)', [paragraph([image('https://github.com/officialaetherschedule/riqtit-chat/assets/img/header/logo.svg')])]],
])('parses %p', (input, output) => {
	expect(parse(input)).toEqual(output);
});
