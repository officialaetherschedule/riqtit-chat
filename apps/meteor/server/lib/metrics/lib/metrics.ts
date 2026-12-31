import { performance } from 'node:perf_hooks';

import client from 'prom-client';

const percentiles = [0.01, 0.1, 0.5, 0.9, 0.95, 0.99, 1];

const latencyBuckets = [0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1.0, 2.5, 5.0, 7.5, 10.0];
const queueWaitBuckets = [1, 5, 10, 30, 60, 120, 300, 600, 900, 1800, 3600];

export const metrics = {
	deprecations: new client.Counter({
		name: 'riqtit_deprecations',
		labelNames: ['type', 'kind', 'name', 'params'],
		help: 'cumulated number of deprecations being used',
	}),
	deprecationsTotal: new client.Counter({
		name: 'riqtit_deprecations_total',
		labelNames: ['type', 'kind', 'name', 'params'],
		help: 'cumulated number of deprecations being used',
	}),
	metricsRequests: new client.Counter({
		name: 'riqtit_metrics_requests',
		labelNames: ['notification_type'],
		help: 'cumulated number of calls to the metrics endpoint',
	}),
	metricsRequestsTotal: new client.Counter({
		name: 'riqtit_metrics_requests_total',
		labelNames: ['notification_type'],
		help: 'cumulated number of calls to the metrics endpoint',
	}),
	metricsSize: new client.Gauge({
		name: 'riqtit_metrics_size',
		help: 'size of the metrics response in chars',
	}),
	info: new client.Gauge({
		name: 'riqtit_info',
		labelNames: ['version', 'unique_id', 'site_url'],
		help: 'Riqtit info',
	}),
	meteorMethods: new client.Summary({
		name: 'riqtit_meteor_methods',
		help: 'summary of meteor methods count and time',
		labelNames: ['method', 'has_connection', 'has_user'],
		percentiles,
	}),
	meteorMethodsSeconds: new client.Histogram({
		name: 'riqtit_meteor_methods_seconds',
		help: 'histogram of meteor methods count and time in seconds',
		labelNames: ['method', 'has_connection', 'has_user'],
		buckets: latencyBuckets,
	}),
	riqtitCallbacks: new client.Summary({
		name: 'riqtit_callbacks',
		help: 'summary of riqtit callbacks count and time',
		labelNames: ['hook', 'callback'],
		percentiles,
	}),
	riqtitCallbacksSeconds: new client.Histogram({
		name: 'riqtit_callbacks_seconds',
		help: 'histogram of riqtit callbacks count and time in seconds',
		labelNames: ['hook', 'callback'],
		buckets: latencyBuckets,
	}),
	riqtitHooks: new client.Summary({
		name: 'riqtit_hooks',
		help: 'summary of riqtit hooks count and time',
		labelNames: ['hook', 'callbacks_length'],
		percentiles,
	}),
	riqtitHooksSeconds: new client.Histogram({
		name: 'riqtit_hooks_seconds',
		help: 'histogram of riqtit hooks count and time in seconds',
		labelNames: ['hook', 'callbacks_length'],
		buckets: latencyBuckets,
	}),
	riqtitRestApi: new client.Summary({
		name: 'riqtit_rest_api',
		help: 'summary of riqtit rest api count and time',
		labelNames: ['method', 'entrypoint', 'user_agent', 'status', 'version'],
		percentiles,
	}),
	riqtitRestApiSeconds: new client.Histogram({
		name: 'riqtit_rest_api_seconds',
		help: 'histogram of riqtit rest api count and time in seconds',
		labelNames: ['method', 'entrypoint', 'status', 'version'],
		buckets: latencyBuckets,
	}),
	riqtitRestApiResponseSizeBytes: new client.Histogram({
		name: 'riqtit_rest_api_response_size_bytes',
		help: 'histogram of riqtit rest api response sizes in bytes',
		labelNames: ['method', 'entrypoint', 'status', 'version'],
		buckets: [0, 100, 1000, 10000, 100000, 1000000, 10000000, 100000000, 1000000000],
	}),
	riqtitRestApiActiveRequests: new client.Gauge({
		name: 'riqtit_rest_api_active_requests',
		help: 'number of currently active rest api requests',
		labelNames: ['method'],
	}),

	meteorSubscriptions: new client.Summary({
		name: 'riqtit_meteor_subscriptions',
		help: 'summary of meteor subscriptions count and time',
		labelNames: ['subscription'],
		percentiles,
	}),
	meteorSubscriptionsSeconds: new client.Histogram({
		name: 'riqtit_meteor_subscriptions_seconds',
		help: 'histogram of meteor subscriptions count and time in seconds',
		labelNames: ['subscription'],
		buckets: latencyBuckets,
	}),

	messagesSent: new client.Counter({
		name: 'riqtit_message_sent',
		help: 'cumulated number of messages sent',
	}),
	messagesSentTotal: new client.Counter({
		name: 'riqtit_messages_sent_total',
		help: 'cumulated number of messages sent',
	}),
	notificationsSent: new client.Counter({
		name: 'riqtit_notification_sent',
		labelNames: ['notification_type'],
		help: 'cumulated number of notifications sent',
	}),
	notificationsSentTotal: new client.Counter({
		name: 'riqtit_notifications_sent_total',
		labelNames: ['notification_type'],
		help: 'cumulated number of notifications sent',
	}),
	messageRoundtripTime: new client.Summary({
		name: 'riqtit_messages_roundtrip_time_summary',
		help: 'time spent by a message from save to receive back',
		percentiles,
		maxAgeSeconds: 60,
		ageBuckets: 5,
		// pruneAgedBuckets: true, // Type not added to prom-client on 14.2 https://github.com/siimon/prom-client/pull/558
	}),
	messageRoundtripTimeSeconds: new client.Histogram({
		name: 'riqtit_messages_roundtrip_time_seconds',
		help: 'time in seconds spent by a message from save to receive back',
		buckets: latencyBuckets,
	}),

	ddpSessions: new client.Gauge({
		name: 'riqtit_ddp_sessions_count',
		help: 'number of open ddp sessions',
	}),
	ddpAuthenticatedSessions: new client.Gauge({
		name: 'riqtit_ddp_sessions_auth',
		help: 'number of authenticated open ddp sessions',
	}),
	ddpConnectedUsers: new client.Gauge({
		name: 'riqtit_ddp_connected_users',
		help: 'number of unique connected users',
	}),
	ddpRateLimitExceeded: new client.Counter({
		name: 'riqtit_ddp_rate_limit_exceeded',
		labelNames: ['limit_name', 'user_id', 'client_address', 'type', 'name', 'connection_id'],
		help: 'number of times a ddp rate limiter was exceeded',
	}),
	ddpRateLimitExceededTotal: new client.Counter({
		name: 'riqtit_ddp_rate_limit_exceeded_total',
		labelNames: ['limit_name', 'user_id', 'client_address', 'type', 'name', 'connection_id'],
		help: 'number of times a ddp rate limiter was exceeded',
	}),

	version: new client.Gauge({
		name: 'riqtit_version',
		labelNames: ['version'],
		help: 'Riqtit version',
	}),
	migration: new client.Gauge({ name: 'riqtit_migration', help: 'migration versoin' }),
	instanceCount: new client.Gauge({
		name: 'riqtit_instance_count',
		help: 'instances running',
	}),
	pushQueue: new client.Gauge({
		name: 'riqtit_push_queue',
		labelNames: ['queue'],
		help: 'push queue',
	}),

	// User statistics
	totalUsers: new client.Gauge({ name: 'riqtit_users_total', help: 'total of users' }),
	activeUsers: new client.Gauge({
		name: 'riqtit_users_active',
		help: 'total of active users',
	}),
	nonActiveUsers: new client.Gauge({
		name: 'riqtit_users_non_active',
		help: 'total of non active users',
	}),
	onlineUsers: new client.Gauge({
		name: 'riqtit_users_online',
		help: 'total of users online',
	}),
	awayUsers: new client.Gauge({
		name: 'riqtit_users_away',
		help: 'total of users away',
	}),
	offlineUsers: new client.Gauge({
		name: 'riqtit_users_offline',
		help: 'total of users offline',
	}),

	// Room statistics
	totalRooms: new client.Gauge({ name: 'riqtit_rooms_total', help: 'total of rooms' }),
	totalChannels: new client.Gauge({
		name: 'riqtit_channels_total',
		help: 'total of public rooms/channels',
	}),
	totalPrivateGroups: new client.Gauge({
		name: 'riqtit_private_groups_total',
		help: 'total of private rooms',
	}),
	totalDirect: new client.Gauge({
		name: 'riqtit_direct_total',
		help: 'total of direct rooms',
	}),
	totalLivechat: new client.Gauge({
		name: 'riqtit_livechat_total',
		help: 'total of livechat rooms',
	}),

	// Message statistics
	totalMessages: new client.Gauge({
		name: 'riqtit_messages_total',
		help: 'total of messages',
	}),
	totalChannelMessages: new client.Gauge({
		name: 'riqtit_channel_messages_total',
		help: 'total of messages in public rooms',
	}),
	totalPrivateGroupMessages: new client.Gauge({
		name: 'riqtit_private_group_messages_total',
		help: 'total of messages in private rooms',
	}),
	totalDirectMessages: new client.Gauge({
		name: 'riqtit_direct_messages_total',
		help: 'total of messages in direct rooms',
	}),
	totalLivechatMessages: new client.Gauge({
		name: 'riqtit_livechat_messages_total',
		help: 'total of messages in livechat rooms',
	}),

	// Apps metrics
	totalAppsInstalled: new client.Gauge({
		name: 'riqtit_apps_installed',
		help: 'total apps installed',
	}),
	totalAppsEnabled: new client.Gauge({
		name: 'riqtit_apps_enabled',
		help: 'total apps enabled',
	}),
	totalAppsFailed: new client.Gauge({
		name: 'riqtit_apps_failed',
		help: 'total apps that failed to load',
	}),
	appBridgeMethods: new client.Summary({
		name: 'riqtit_apps_bridge_methods',
		help: 'summary of app bridge method calls count and time',
		labelNames: ['bridge', 'method', 'app_id'],
		percentiles,
	}),
	appBridgeMethodsSeconds: new client.Histogram({
		name: 'riqtit_apps_bridge_methods_seconds',
		help: 'histogram of app bridge method calls count and time in seconds',
		labelNames: ['bridge', 'method', 'app_id'],
		buckets: latencyBuckets,
	}),

	// Meteor Facts
	meteorFacts: new client.Gauge({
		name: 'riqtit_meteor_facts',
		labelNames: ['pkg', 'fact'],
		help: 'internal meteor facts',
	}),

	// Livechat metrics
	totalLivechatVisitors: new client.Gauge({ name: 'riqtit_visitors_total', help: 'total of visitors' }),
	totalLivechatAgents: new client.Gauge({ name: 'riqtit_agents_total', help: 'total of agents' }),
	totalLivechatWebhooksSuccess: new client.Counter({
		name: 'riqtit_livechat_webhooks_success',
		help: 'successful livechat webhooks',
	}),
	totalLivechatWebhooksSuccessTotal: new client.Counter({
		name: 'riqtit_livechat_webhooks_success_total',
		help: 'successful livechat webhooks',
	}),
	totalLivechatWebhooksFailures: new client.Counter({
		name: 'riqtit_livechat_webhooks_failures',
		help: 'failed livechat webhooks',
	}),
	totalLivechatWebhooksFailuresTotal: new client.Counter({
		name: 'riqtit_livechat_webhooks_failures_total',
		help: 'failed livechat webhooks',
	}),

	totalItemsProcessedByQueue: new client.Counter({
		name: 'riqtit_queue_items_processed_total',
		labelNames: ['queue'],
		help: 'Total number of items processed by Riqtit Omni queues',
	}),
	totalItemsFailedByQueue: new client.Counter({
		name: 'riqtit_queue_items_failed_total',
		labelNames: ['queue'],
		help: 'Total number of items failed by Riqtit Omni queues',
	}),
	totalItemsProcessedByReconciliationQueue: new client.Counter({
		name: 'riqtit_reconciliation_queue_items_processed_total',
		labelNames: ['queue', 'action'],
		help: 'Total number of items processed by the Omnichannel queue that were reconciled before processing',
	}),
	timeToQueueProcessingByQueue: new client.Summary({
		name: 'riqtit_queue_wait_time_seconds',
		labelNames: ['queue'],
		help: 'Time taken in seconds for an item to be processed for the first time by Omni queues',
		percentiles,
	}),
	timeToQueueProcessingByQueueHistogram: new client.Histogram({
		name: 'riqtit_queue_wait_duration_seconds',
		labelNames: ['queue'],
		help: 'Histogram of time taken in seconds for an item to be processed for the first time by Omni queues',
		buckets: queueWaitBuckets,
	}),
};

// Metrics
let eluBase = performance.eventLoopUtilization();

new client.Gauge({
	name: 'nodejs_event_loop_utilization_ratio',
	help: 'Event Loop Utilization (ELU) as reported by NodeJS',
	collect() {
		this.set(performance.eventLoopUtilization(eluBase).utilization);
		eluBase = performance.eventLoopUtilization();
	},
});
