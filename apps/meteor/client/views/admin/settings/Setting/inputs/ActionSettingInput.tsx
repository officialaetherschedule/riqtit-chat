import { isActionSettingWithEndpoint } from '@riqtit/core-typings';
import type { ServerMethods } from '@riqtit/ddp-client';
import type { PathPattern, Method } from '@riqtit/rest-typings';
import type { TranslationKey } from '@riqtit/ui-contexts';

import EndpointActionInput from './EndpointActionInput';
import MethodActionInput from './MethodActionInput';
import type { SettingInputProps } from './types';

export type ActionSettingInputProps = SettingInputProps & {
	value: keyof ServerMethods | { method: Method; path: PathPattern };
	actionText: TranslationKey;
	sectionChanged: boolean;
};

function ActionSettingInput({ value, ...rest }: ActionSettingInputProps) {
	if (isActionSettingWithEndpoint(value)) {
		return <EndpointActionInput endpoint={{ method: value.method, path: value.path }} {...rest} />;
	}

	return <MethodActionInput value={value} {...rest} />;
}

export default ActionSettingInput;
