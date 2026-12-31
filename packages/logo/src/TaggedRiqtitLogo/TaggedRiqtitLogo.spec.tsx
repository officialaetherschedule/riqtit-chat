import { render, screen } from '@testing-library/react';

import TaggedRiqtitLogo from './TaggedRiqtitLogo';

it('renders the Riqtit logo', () => {
	render(<TaggedRiqtitLogo />);
	expect(screen.getByLabelText('Riqtit')).toBeInstanceOf(SVGSVGElement);
});
