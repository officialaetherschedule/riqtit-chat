import type { IVideoConferenceExtender } from '@riqtit/apps-engine/definition/accessors/IVideoConferenceExtend';
import { RiqtitAssociationModel } from '@riqtit/apps-engine/definition/metadata/RiqtitAssociations';
import type { VideoConference, VideoConferenceMember } from '@riqtit/apps-engine/definition/videoConferences/IVideoConference';
import type { IVideoConferenceUser } from '@riqtit/apps-engine/definition/videoConferences/IVideoConferenceUser';

export class VideoConferenceExtender implements IVideoConferenceExtender {
	public kind: RiqtitAssociationModel.VIDEO_CONFERENCE;

	constructor(private videoConference: VideoConference) {
		this.kind = RiqtitAssociationModel.VIDEO_CONFERENCE;
	}

	public setProviderData(value: Record<string, unknown>): IVideoConferenceExtender {
		this.videoConference.providerData = value;

		return this;
	}

	public setStatus(value: VideoConference['status']): IVideoConferenceExtender {
		this.videoConference.status = value;

		return this;
	}

	public setEndedBy(value: IVideoConferenceUser['_id']): IVideoConferenceExtender {
		this.videoConference.endedBy = {
			_id: value,
			// Name and username will be loaded automatically by the bridge
			username: '',
			name: '',
		};

		return this;
	}

	public setEndedAt(value: VideoConference['endedAt']): IVideoConferenceExtender {
		this.videoConference.endedAt = value;

		return this;
	}

	public addUser(userId: VideoConferenceMember['_id'], ts?: VideoConferenceMember['ts']): IVideoConferenceExtender {
		this.videoConference.users.push({
			_id: userId,
			ts,
			// Name and username will be loaded automatically by the bridge
			username: '',
			name: '',
		});

		return this;
	}

	public setDiscussionRid(rid: VideoConference['discussionRid']): IVideoConferenceExtender {
		this.videoConference.discussionRid = rid;

		return this;
	}

	public getVideoConference(): VideoConference {
		return structuredClone(this.videoConference);
	}
}
