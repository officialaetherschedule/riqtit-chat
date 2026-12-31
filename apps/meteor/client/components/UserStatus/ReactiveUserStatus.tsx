import type { IUser } from '@riqtit/core-typings';
import { UserStatus } from '@riqtit/ui-client';
import { useUserPresence } from '@riqtit/ui-contexts';
import type { ComponentProps } from 'react';
import { memo } from 'react';

export type ReactiveUserStatusProps = {
	uid: IUser['_id'];
} & ComponentProps<typeof UserStatus.UserStatus>;

const ReactiveUserStatus = ({ uid, ...props }: ReactiveUserStatusProps) => {
	const status = useUserPresence(uid)?.status;
	return <UserStatus.UserStatus status={status} {...props} />;
};

export default memo(ReactiveUserStatus);
