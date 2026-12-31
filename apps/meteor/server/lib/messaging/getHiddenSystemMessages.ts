import type { MessageTypesValues, IRoom } from '@riqtit/core-typings';

import { expandSystemMessageOptions } from '../systemMessage/hideSystemMessage';

export const getHiddenSystemMessages = (room: Pick<IRoom, 'sysMes'>, hiddenSystemMessages: MessageTypesValues[]): MessageTypesValues[] => {
	return Array.isArray(room?.sysMes) ? room.sysMes : [...expandSystemMessageOptions(hiddenSystemMessages)];
};
