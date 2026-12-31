// Riqtit CE: no-op stub replacing Riqtit EE module "@riqtit/omnichannel-services"
import { ServiceClassInternal } from '@riqtit/core-services';

export class QueueWorker extends ServiceClassInternal {
	protected name = 'queue-worker';

	public constructor(
		private readonly db: unknown,
		private readonly logger: unknown,
	) {
		super();
	}
}

export class OmnichannelTranscript extends ServiceClassInternal {
	protected name = 'omnichannel-transcript';

	public constructor(
		private readonly logger: unknown,
		private readonly i18n: unknown,
	) {
		super();
	}
}
