import { useStatistics } from '../../../hooks/useStatistics';

export const useIsSelfHosted = (): { isSelfHosted: boolean; isLoading: boolean } => {
	const { data, isLoading } = useStatistics();

	const isSelfHosted = data?.deploy?.platform !== 'riqtit-cloud';

	return { isSelfHosted, isLoading };
};
