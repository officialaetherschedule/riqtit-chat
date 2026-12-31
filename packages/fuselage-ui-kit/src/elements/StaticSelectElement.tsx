import { SelectFiltered } from '@riqtit/fuselage';
import type * as UiKit from '@riqtit/ui-kit';
import { memo, useCallback, useMemo } from 'react';

import { useStringFromTextObject } from '../hooks/useStringFromTextObject';
import { useUiKitState } from '../hooks/useUiKitState';
import type { BlockProps } from '../utils/BlockProps';

export type StaticSelectElementProps = BlockProps<UiKit.StaticSelectElement>;

const StaticSelectElement = ({ block, context }: StaticSelectElementProps) => {
	const [{ loading, value, error }, action] = useUiKitState(block, context);
	const fromTextObjectToString = useStringFromTextObject();

	const options = useMemo<[string, string][]>(
		() => block.options.map((option) => [option.value, fromTextObjectToString(option.text) ?? '']),
		[block.options, fromTextObjectToString],
	);

	const handleChange = useCallback(
		(value: string) => {
			void action({ target: { value } });
		},
		[action],
	);

	return (
		<SelectFiltered
			value={value}
			disabled={loading}
			error={error}
			options={options}
			placeholder={fromTextObjectToString(block.placeholder)}
			autoFocus={block.focus_on_load}
			onChange={handleChange}
		/>
	);
};

export default memo(StaticSelectElement);
