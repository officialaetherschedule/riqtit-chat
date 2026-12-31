import { RiqtitLogo } from '@riqtit/logo';
import { useTranslation } from 'react-i18next';

import styles from './styles.module.scss';
import { createClassName } from '../../helpers/createClassName';

export type PoweredByProps = {
	className?: string;
};

export const PoweredBy = ({ className, ...props }: PoweredByProps) => {
	const { t } = useTranslation();

	return (
		<h3 data-qa='livechat-watermark' className={createClassName(styles, 'powered-by', {}, [className])} {...props}>
			{t('powered_by_riqtit').split('Riqtit')[0]}
			<a className={createClassName(styles, 'powered-by__logo')} href='https://github.com/officialaetherschedule/riqtit-chat' target='_blank' rel='noopener noreferrer'>
				<RiqtitLogo />
			</a>
			{t('powered_by_riqtit').split('Riqtit')[1]}
		</h3>
	);
};

export default PoweredBy;
