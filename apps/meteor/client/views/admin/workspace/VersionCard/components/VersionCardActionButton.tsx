import { Button } from '@riqtit/fuselage';
import { useStableCallback } from '@riqtit/fuselage-hooks';
import type { LocationPathname } from '@riqtit/ui-contexts';
import { useRouter } from '@riqtit/ui-contexts';
import type { ReactNode } from 'react';
import { memo } from 'react';

export type VersionCardActionButtonProps =
	| {
			path: LocationPathname;
			label: ReactNode;
	  }
	| {
			action: () => void;
			label: ReactNode;
	  };

const VersionCardActionButton = (item: VersionCardActionButtonProps) => {
	const router = useRouter();

	const handleActionButton = useStableCallback(() => {
		if ('action' in item) {
			return item.action();
		}

		router.navigate(item.path);
	});

	return (
		<Button variant='primary' onClick={() => handleActionButton()}>
			{item.label}
		</Button>
	);
};

export default memo(VersionCardActionButton);
