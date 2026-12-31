import type { InputBoxProps } from '@riqtit/fuselage';
import { Box, InputBox } from '@riqtit/fuselage';

type WorkspaceUrlInputProps = Omit<InputBoxProps, 'type'> & {
	domain: string;
};

const WorkspaceUrlInput = ({ domain, ...props }: WorkspaceUrlInputProps) => (
	<InputBox
		type='text'
		{...props}
		endAddon={
			<Box
				borderInlineStart='2px solid'
				marginBlock='neg-x8'
				paddingBlock={8}
				borderColor='neutral-500'
				color='info'
				paddingInlineStart={12}
			>
				{domain}
			</Box>
		}
	/>
);

export default WorkspaceUrlInput;
