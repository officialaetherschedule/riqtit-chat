import { Logger } from '@riqtit/logger';

const logger = new Logger('SlackBridge');

export const connLogger = logger.section('Connection');
export const classLogger = logger.section('Class');
export const slackLogger = logger.section('Slack');
export const riqtitLogger = logger.section('Riqtit');
