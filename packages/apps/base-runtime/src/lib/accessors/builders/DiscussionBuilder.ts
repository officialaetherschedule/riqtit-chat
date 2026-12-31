import type { IDiscussionBuilder } from '@riqtit/apps-engine/definition/accessors/IDiscussionBuilder';
import type { IMessage } from '@riqtit/apps-engine/definition/messages/IMessage';
import { RiqtitAssociationModel } from '@riqtit/apps-engine/definition/metadata/RiqtitAssociations';
import type { IRoom } from '@riqtit/apps-engine/definition/rooms/IRoom';
import { RoomType } from '@riqtit/apps-engine/definition/rooms/RoomType';

import { RoomBuilder } from './RoomBuilder';

export class DiscussionBuilder extends RoomBuilder implements IDiscussionBuilder {
	declare public kind: RiqtitAssociationModel.DISCUSSION;

	private reply?: string;

	private parentMessage?: IMessage;

	constructor(data?: Partial<IRoom>) {
		super(data);
		this.kind = RiqtitAssociationModel.DISCUSSION;
		this.room.type = RoomType.PRIVATE_GROUP;
	}

	public setParentRoom(parentRoom: IRoom): IDiscussionBuilder {
		this.room.parentRoom = parentRoom;
		return this;
	}

	public getParentRoom(): IRoom {
		return this.room.parentRoom;
	}

	public setReply(reply: string): IDiscussionBuilder {
		this.reply = reply;
		return this;
	}

	public getReply(): string {
		return this.reply;
	}

	public setParentMessage(parentMessage: IMessage): IDiscussionBuilder {
		this.parentMessage = parentMessage;
		return this;
	}

	public getParentMessage(): IMessage {
		return this.parentMessage;
	}
}
