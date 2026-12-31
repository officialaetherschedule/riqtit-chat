import type { IRoom } from '@riqtit/core-typings';
import { isRoomNativeFederated, isRoomXMPPHostedMuc } from '@riqtit/core-typings';

/** Whether invites to `room` name remote members by raw username, since their user record is created only once they are added. */
export const invitesByRawUsername = (room: IRoom): boolean => isRoomNativeFederated(room) || isRoomXMPPHostedMuc(room);
