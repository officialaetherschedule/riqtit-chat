import { Logger } from '@riqtit/logger';
import { performance } from 'universal-perf-hooks';

import { callbacks } from '../lib/callbacks';
import { metrics, StatsTracker } from '../lib/metrics';

callbacks.setLogger(new Logger('Callbacks'));

callbacks.setMetricsTrackers({
	trackCallback: ({ hook, id }) => {
		const start = performance.now();

		const stopTimer = metrics.riqtitCallbacks.startTimer({ hook, callback: id });
		const stopHistogram = metrics.riqtitCallbacksSeconds.startTimer({ hook, callback: id });

		return (): void => {
			const end = performance.now();
			StatsTracker.timing('callbacks.time', end - start, [`hook:${hook}`, `callback:${id}`]);

			stopTimer();
			stopHistogram();
		};
	},
	trackHook: ({ hook, length }) => {
		const stopTimer = metrics.riqtitHooks.startTimer({
			hook,
			callbacks_length: length,
		});
		const stopHistogram = metrics.riqtitHooksSeconds.startTimer({
			hook,
			callbacks_length: length,
		});
		return (): void => {
			stopTimer();
			stopHistogram();
		};
	},
});
