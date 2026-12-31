// Riqtit CE: no-op stub replacing Rocket.Chat EE module "@rocket.chat/license/src/validation/validateLimit"
import type { LicenseBehavior } from '@rocket.chat/core-typings';

export const validateWarnLimit = (_max: number, _value: number, _behavior?: LicenseBehavior): boolean => true;
