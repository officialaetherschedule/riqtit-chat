import type { IRole } from '@riqtit/core-typings';
import { Box, Button } from '@riqtit/fuselage';
import { useStableCallback } from '@riqtit/fuselage-hooks';
import { GenericTableHeaderCell } from '@riqtit/ui-client';
import { useRoute } from '@riqtit/ui-contexts';
import { memo } from 'react';

export type RoleHeaderProps = {
	_id: IRole['_id'];
	name: IRole['name'];
	description: IRole['description'];
};

const RoleHeader = ({ _id, name, description }: RoleHeaderProps) => {
	const router = useRoute('admin-permissions');

	const handleEditRole = useStableCallback(() => {
		router.push({
			context: 'edit',
			_id,
		});
	});

	return (
		<GenericTableHeaderCell>
			<Box marginInline='neg-x4'>
				<Button size='small' icon='edit' variant='secondary' onClick={handleEditRole}>
					{description || name}
				</Button>
			</Box>
		</GenericTableHeaderCell>
	);
};

export default memo(RoleHeader);
