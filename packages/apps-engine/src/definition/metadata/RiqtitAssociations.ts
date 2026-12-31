export enum RiqtitAssociationModel {
	ROOM = 'room',
	DISCUSSION = 'discussion',
	MESSAGE = 'message',
	LIVECHAT_MESSAGE = 'livechat-message',
	USER = 'user',
	FILE = 'file',
	MISC = 'misc',
	VIDEO_CONFERENCE = 'video-conference',
}

export class RiqtitAssociationRecord {
	constructor(
		private model: RiqtitAssociationModel,
		private id: string,
	) {}

	public getModel() {
		return this.model;
	}

	public getID() {
		return this.id;
	}
}
