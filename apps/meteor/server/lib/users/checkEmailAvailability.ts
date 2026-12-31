import { Users } from '@riqtit/models';

export const checkEmailAvailability = async function (email: string): Promise<boolean> {
	return !(await Users.findOneByEmailAddress(email));
};
