import { Tag } from '@riqtit/fuselage';

export type UserInfoABACAttributeProps = {
	attribute: string;
};

const UserInfoABACAttribute = ({ attribute }: UserInfoABACAttributeProps) => {
	return <Tag variant='secondary-warning'>{attribute}</Tag>;
};

export default UserInfoABACAttribute;
