import type { PresenceScope } from '@riqtit/core-services';
import type { IUser } from '@riqtit/core-typings';

export const NOTHING_HIDDEN: PresenceScope = { hideAll: false };

export const isHiddenFor = (scope: PresenceScope, id: IUser['_id']): boolean => scope.hideAll || Boolean(scope.hidden?.includes(id));

export const scopeHidesAnyone = (scope: PresenceScope): boolean => scope.hideAll || Boolean(scope.hidden?.length);

export const hiddenIds = (scope: Extract<PresenceScope, { hideAll: false }>): IUser['_id'][] => scope.hidden ?? [];
