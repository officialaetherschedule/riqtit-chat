import type { SearchFilterSuggestion } from '@riqtit/ai-search';
import { Icon } from '@riqtit/fuselage';
import { useUserRoom } from '@riqtit/ui-contexts';
import type { ReactElement } from 'react';

import { RoomIcon } from '../../components/RoomIcon';

export type NavBarSearchFilterSuggestionIconProps = {
	suggestion: SearchFilterSuggestion;
};

const NavBarSearchFilterSuggestionIcon = ({ suggestion }: NavBarSearchFilterSuggestionIconProps): ReactElement => {
	const room = useUserRoom(suggestion.meta?.rid ?? '');

	if (room) {
		return <RoomIcon room={room} size='x16' />;
	}

	return <Icon name={suggestion.icon} size='x16' />;
};

export default NavBarSearchFilterSuggestionIcon;
