import { render, screen } from '@testing-library/react';

import RiqtitLogo from './RiqtitLogo';

it('renders the Riqtit logo', () => {
	render(<RiqtitLogo />);
	expect(screen.getByLabelText('Riqtit')).toBeInstanceOf(SVGSVGElement);
});
