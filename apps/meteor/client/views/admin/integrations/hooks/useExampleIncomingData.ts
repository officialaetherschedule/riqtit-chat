import type { INewIncomingIntegration } from '@riqtit/core-typings';
import { useAbsoluteUrl } from '@riqtit/ui-contexts';
import { useMemo } from 'react';

type UseExampleDataParams = {
	additionalFields: Partial<INewIncomingIntegration>;
	url: string;
};

export function useExampleData({
	additionalFields,
	url,
}: UseExampleDataParams): [integrationObj: Partial<INewIncomingIntegration>, curl: string] {
	const imageUrl = useAbsoluteUrl()('/images/integration-attachment-example.png');
	return useMemo(() => {
		const exampleData = {
			...additionalFields,
			text: 'Example message',
			attachments: [
				{
					title: 'Riqtit',
					title_link: 'https://github.com/officialaetherschedule/riqtit-chat',
					text: 'Riqtit, the best open source chat',
					image_url: imageUrl,
					color: '#764FA5',
				},
			],
		};

		return [exampleData, `curl -X POST -H 'Content-Type: application/json' --data '${JSON.stringify(exampleData)}' ${url}`];
	}, [additionalFields, url, imageUrl]);
}
