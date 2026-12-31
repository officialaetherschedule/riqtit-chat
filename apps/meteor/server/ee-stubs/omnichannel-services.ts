// Riqtit CE: no-op stub replacing Rocket.Chat EE module "@rocket.chat/omnichannel-services"
import { ServiceClassInternal } from '@rocket.chat/core-services';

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
