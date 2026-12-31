import type { IUser } from '@riqtit/core-typings';
import type { Box } from '@riqtit/fuselage';
import type { ComponentProps, ReactNode } from 'react';

import { UserCardUsername } from '../UserCard';

export type UserInfoUsernameProps = {
	username: IUser['username'];
	status: ReactNode;
} & ComponentProps<typeof Box>;

const UserInfoUsername = ({ username, status, ...props }: UserInfoUsernameProps) => (
	<UserCardUsername name={username} status={status} {...props} />
);

export default UserInfoUsername;
