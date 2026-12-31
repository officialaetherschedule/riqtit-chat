import type { IModify } from '@riqtit/apps-engine/definition/accessors/IModify';
import type { IRead } from '@riqtit/apps-engine/definition/accessors/IRead';
import type { IRoom } from '@riqtit/apps-engine/definition/rooms/IRoom';
import { RoomType } from '@riqtit/apps-engine/definition/rooms/RoomType';
import type { IUser } from '@riqtit/apps-engine/definition/users/IUser';

import type { Block } from './blocks';

import { APP_ALIAS } from './config';

/**
 * Message delivery helpers. Everything the app posts is sent by the app's own
 * user, is non-groupable and uses the "Riqtit Savings" alias.
 */

export async function sendAppCard(modify: IModify, read: IRead, room: IRoom, blocks: Array<Block>, text: string): Promise<void> {
	const appUser = await read.getUserReader().getAppUser();
	if (!appUser) {
		throw new Error('Unable to resolve the app user; cannot post the message.');
	}

	const builder = modify.getCreator()
		.startMessage()
		.setRoom(room)
		.setSender(appUser)
		.setUsernameAlias(APP_ALIAS)
		.setGroupable(false)
		.setText(text)
		.setBlocks(blocks);

	await modify.getCreator().finish(builder);
}

/**
 * Delivers a personal (private) block-kit message to `user`.
 *
 * Delivery preference: the direct room the command ran in (if any), otherwise
 * the existing direct room between the user and the app user, otherwise a new
 * direct room is created. If no direct room can be obtained at all, the text
 * is sent as an ephemeral notification in `fallbackRoom` (visible only to the
 * recipient).
 */
export async function deliverPersonalMessage(
	modify: IModify,
	read: IRead,
	user: IUser,
	blocks: Array<Block>,
	text: string,
	fallbackRoom?: IRoom,
): Promise<void> {
	let room: IRoom | undefined;

	if (fallbackRoom && fallbackRoom.type === RoomType.DIRECT_MESSAGE) {
		room = fallbackRoom;
	}

	if (!room) {
		const appUser = await read.getUserReader().getAppUser();
		if (appUser?.username && user.username) {
			room = await read.getRoomReader().getDirectByUsernames([appUser.username, user.username]);

			if (!room) {
				const roomBuilder = modify.getCreator()
					.startRoom()
					.setType(RoomType.DIRECT_MESSAGE)
					.setCreator(appUser)
					.setMembersToBeAddedByUsernames([user.username]);

				const roomId = await modify.getCreator().finish(roomBuilder);
				room = (await read.getRoomReader().getById(roomId)) ?? undefined;
			}
		}
	}

	if (room) {
		await sendAppCard(modify, read, room, blocks, text);
		return;
	}

	if (fallbackRoom) {
		const appUser = await read.getUserReader().getAppUser();
		if (appUser) {
			const message = read.getNotifier()
				.getMessageBuilder()
				.setRoom(fallbackRoom)
				.setSender(appUser)
				.setText(text)
				.getMessage();

			await read.getNotifier().notifyUser(user, message);
		}
	}
}
