import { Text, Throbber } from '@riqtit/fuselage';

const LoadingMessagesIndicator = () => (
	<Text color='default'>
		<Throbber inheritColor />
	</Text>
);

export default LoadingMessagesIndicator;
