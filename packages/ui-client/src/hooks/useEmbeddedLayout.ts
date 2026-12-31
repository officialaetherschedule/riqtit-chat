import { useLayout } from '@riqtit/ui-contexts';

export const useEmbeddedLayout = () => useLayout().isEmbedded;
