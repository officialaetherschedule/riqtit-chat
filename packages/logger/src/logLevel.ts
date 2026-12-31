import { Emitter } from '@riqtit/emitter';

export type LogLevelSetting = '0' | '1' | '2';

export const logLevel = new Emitter<{
	changed: LogLevelSetting;
}>();
