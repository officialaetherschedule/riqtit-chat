import { Icon } from '@riqtit/fuselage';
import { TooltipWrapper } from '@riqtit/layout';

type InformationTooltipTriggerProps = {
	text: string;
};

const InformationTooltipTrigger = ({ text }: InformationTooltipTriggerProps) => (
	<TooltipWrapper text={text}>
		<Icon name='info' />
	</TooltipWrapper>
);

export default InformationTooltipTrigger;
