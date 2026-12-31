import { createStreamAdapter } from '@riqtit/ddp-server';
import { InstanceStatus } from '@riqtit/instance-status';
import { NotificationsModule } from '@riqtit/streamer';

import { ddpServer } from '../../../realtime/ddpServer';

const notifications = new NotificationsModule(createStreamAdapter(ddpServer), InstanceStatus.id());

notifications.configure();

export default notifications;
