// This is a JS File that was renamed to TS so it won't lose its git history when converted to TS
// TODO: Remove the following lint/ts instructions when the file gets properly converted
/* oxlint-disable-next-line @typescript-eslint/ban-ts-comment */
// @ts-nocheck
import util from 'node:util';

import { Messages, Rooms, Users } from '@riqtit/models';
import { Random } from '@riqtit/random';
import { Accounts } from 'meteor/accounts-base';
import _ from 'underscore';

import { riqtitLogger } from './logger';
import { sleep } from '../../../lib/utils/sleep';
import { callbacks } from '../../lib/callbacks';
import { sendMessage } from '../../lib/messages/sendMessage';
import { createRoom } from '../../lib/rooms/createRoom';
import { setUserAvatar } from '../../lib/users/setUserAvatar';
import { getWorkspaceURL } from '../../lib/utils/getURL';
import { settings } from '../../settings';

export default class RiqtitAdapter {
	constructor(slackBridge) {
		riqtitLogger.debug('constructor');
		this.slackBridge = slackBridge;
		this.util = util;
		this.userTags = {};
		this.slackAdapters = [];
	}

	connect() {
		this.registerForEvents();
	}

	disconnect() {
		this.unregisterForEvents();
	}

	addSlack(slack) {
		if (this.slackAdapters.indexOf(slack) < 0) {
			this.slackAdapters.push(slack);
		}
	}

	clearSlackAdapters() {
		this.slackAdapters = [];
	}

	registerForEvents() {
		riqtitLogger.debug('Register for events');
		callbacks.add('afterSaveMessage', this.onMessage.bind(this), callbacks.priority.LOW, 'SlackBridge_Out');
		callbacks.add('afterDeleteMessage', this.onMessageDelete.bind(this), callbacks.priority.LOW, 'SlackBridge_Delete');
		callbacks.add('afterSetReaction', this.onSetReaction.bind(this), callbacks.priority.LOW, 'SlackBridge_SetReaction');
		callbacks.add('afterUnsetReaction', this.onUnSetReaction.bind(this), callbacks.priority.LOW, 'SlackBridge_UnSetReaction');
	}

	unregisterForEvents() {
		riqtitLogger.debug('Unregister for events');
		callbacks.remove('afterSaveMessage', 'SlackBridge_Out');
		callbacks.remove('afterDeleteMessage', 'SlackBridge_Delete');
		callbacks.remove('afterSetReaction', 'SlackBridge_SetReaction');
		callbacks.remove('afterUnsetReaction', 'SlackBridge_UnSetReaction');
	}

	async onMessageDelete(riqtitMessageDeleted) {
		for await (const slack of this.slackAdapters) {
			try {
				if (!slack.getSlackChannel(riqtitMessageDeleted.rid)) {
					// This is on a channel that the riqtit bot is not subscribed on this slack server
					continue;
				}

				riqtitLogger.debug({ msg: 'onRiqtitMessageDelete', riqtitMessageDeleted });
				await slack.postDeleteMessage(riqtitMessageDeleted);
			} catch (err) {
				riqtitLogger.error({ msg: 'Unhandled error onMessageDelete', err });
			}
		}
	}

	async onSetReaction(riqtitMsg, { reaction }) {
		try {
			if (!this.slackBridge.isReactionsEnabled) {
				return;
			}

			riqtitLogger.debug('onRiqtitSetReaction');

			if (riqtitMsg._id && reaction) {
				if (this.slackBridge.reactionsMap.delete(`set${riqtitMsg._id}${reaction}`)) {
					// This was a Slack reaction, we don't need to tell Slack about it
					return;
				}
				if (riqtitMsg) {
					for await (const slack of this.slackAdapters) {
						const slackChannel = slack.getSlackChannel(riqtitMsg.rid);
						if (slackChannel != null) {
							const slackTS = slack.getTimeStamp(riqtitMsg);
							await slack.postReactionAdded(reaction.replace(/:/g, ''), slackChannel.id, slackTS);
						}
					}
				}
			}
		} catch (err) {
			riqtitLogger.error({ msg: 'Unhandled error onSetReaction', err });
		}
	}

	async onUnSetReaction(riqtitMsg, { reaction }) {
		try {
			if (!this.slackBridge.isReactionsEnabled) {
				return;
			}

			riqtitLogger.debug('onRiqtitUnSetReaction');

			if (riqtitMsg._id && reaction) {
				if (this.slackBridge.reactionsMap.delete(`unset${riqtitMsg._id}${reaction}`)) {
					// This was a Slack unset reaction, we don't need to tell Slack about it
					return;
				}

				if (riqtitMsg) {
					for await (const slack of this.slackAdapters) {
						const slackChannel = slack.getSlackChannel(riqtitMsg.rid);
						if (slackChannel != null) {
							const slackTS = slack.getTimeStamp(riqtitMsg);
							await slack.postReactionRemove(reaction.replace(/:/g, ''), slackChannel.id, slackTS);
						}
					}
				}
			}
		} catch (err) {
			riqtitLogger.error({ msg: 'Unhandled error onUnSetReaction', err });
		}
	}

	async onMessage(riqtitMessage) {
		for await (const slack of this.slackAdapters) {
			try {
				if (!slack.getSlackChannel(riqtitMessage.rid)) {
					// This is on a channel that the riqtit bot is not subscribed
					continue;
				}
				riqtitLogger.debug({ msg: 'onRiqtitMessage', riqtitMessage });

				if (riqtitMessage.editedAt) {
					// This is an Edit Event
					await this.processMessageChanged(riqtitMessage, slack);
					continue;
				}
				// Ignore messages originating from Slack
				if (riqtitMessage._id.indexOf('slack-') === 0) {
					continue;
				}

				if (riqtitMessage.file) {
					await this.processFileShare(riqtitMessage, slack);
					continue;
				}

				// A new message from Riqtit
				await this.processSendMessage(riqtitMessage, slack);
			} catch (err) {
				riqtitLogger.error({ msg: 'Unhandled error onMessage', err });
			}
		}

		return riqtitMessage;
	}

	async processSendMessage(riqtitMessage, slack) {
		// Since we got this message, SlackBridge_Out_Enabled is true
		if (settings.get('SlackBridge_Out_All') === true) {
			await slack.postMessage(slack.getSlackChannel(riqtitMessage.rid), riqtitMessage);
		} else {
			// They want to limit to certain groups
			const outSlackChannels = _.pluck(settings.get('SlackBridge_Out_Channels'), '_id') || [];
			// riqtitLogger.debug('Out SlackChannels: ', outSlackChannels);
			if (outSlackChannels.indexOf(riqtitMessage.rid) !== -1) {
				await slack.postMessage(slack.getSlackChannel(riqtitMessage.rid), riqtitMessage);
			}
		}
	}

	getMessageAttachment(riqtitMessage) {
		if (!riqtitMessage.file) {
			return;
		}

		if (!riqtitMessage.attachments || !riqtitMessage.attachments.length) {
			return;
		}

		const fileId = riqtitMessage.file._id;
		return riqtitMessage.attachments.find((attachment) => attachment.title_link && attachment.title_link.indexOf(`/${fileId}/`) >= 0);
	}

	async processFileShare(riqtitMessage, slack) {
		if (!settings.get('SlackBridge_FileUpload_Enabled')) {
			return;
		}

		if (riqtitMessage.file.name) {
			let fileName = riqtitMessage.file.name;
			let text = riqtitMessage.msg;

			const attachment = this.getMessageAttachment(riqtitMessage);
			if (attachment) {
				fileName = getWorkspaceURL(attachment.title_link);
				if (!text) {
					text = attachment.description;
				}
			}

			await slack.postMessage(slack.getSlackChannel(riqtitMessage.rid), { ...riqtitMessage, msg: `${text} ${fileName}` });
		}
	}

	async processMessageChanged(riqtitMessage, slack) {
		if (riqtitMessage) {
			if (riqtitMessage.updatedBySlack) {
				// We have already processed this
				delete riqtitMessage.updatedBySlack;
				return;
			}

			// This was a change from Riqtit
			const slackChannel = slack.getSlackChannel(riqtitMessage.rid);
			await slack.postMessageUpdate(slackChannel, riqtitMessage);
		}
	}

	async getChannel(slackMessage) {
		return slackMessage.channel ? (await this.findChannel(slackMessage.channel)) || this.addChannel(slackMessage.channel) : null;
	}

	async getUser(slackUser) {
		return slackUser ? (await this.findUser(slackUser)) || this.addUser(slackUser) : null;
	}

	createRiqtitID(slackChannel, ts) {
		return `slack-${slackChannel}-${ts.replace(/\./g, '-')}`;
	}

	async findChannel(slackChannelId) {
		return Rooms.findOneByImportId(slackChannelId);
	}

	async getRiqtitUsers(members, slackChannel) {
		const riqtitUsers = [];
		for await (const member of members) {
			if (member !== slackChannel.creator) {
				const riqtitUser = (await this.findUser(member)) || (await this.addUser(member));
				if (riqtitUser && riqtitUser.username) {
					riqtitUsers.push(riqtitUser.username);
				}
			}
		}
		return riqtitUsers;
	}

	async getRiqtitUserCreator(slackChannel) {
		return slackChannel.creator ? (await this.findUser(slackChannel.creator)) || this.addUser(slackChannel.creator) : null;
	}

	async addChannel(slackChannelID, hasRetried = false) {
		riqtitLogger.debug({ msg: 'Adding Riqtit channel from Slack', slackChannelID });
		let addedRoom;

		for await (const slack of this.slackAdapters) {
			if (addedRoom) {
				continue;
			}

			const slackChannel = await slack.slackAPI.getRoomInfo(slackChannelID);
			if (slackChannel) {
				const members = await slack.slackAPI.getMembers(slackChannelID);
				if (!members) {
					riqtitLogger.error('Could not fetch room members');
					continue;
				}

				const riqtitRoom = await Rooms.findOneByName(slackChannel.name);

				if (riqtitRoom || slackChannel.is_general) {
					slackChannel.riqtitId = slackChannel.is_general ? 'GENERAL' : riqtitRoom._id;
					await Rooms.addImportIds(slackChannel.riqtitId, slackChannel.id);
				} else {
					const riqtitUsers = await this.getRiqtitUsers(members, slackChannel);
					const riqtitUserCreator = await this.getRiqtitUserCreator(slackChannel);

					if (!riqtitUserCreator) {
						riqtitLogger.error({ msg: 'Could not fetch room creator information', creator: slackChannel.creator });
						continue;
					}

					try {
						const isPrivate = slackChannel.is_private;
						const riqtitChannel = await createRoom(isPrivate ? 'p' : 'c', slackChannel.name, riqtitUserCreator, riqtitUsers);
						slackChannel.riqtitId = riqtitChannel.rid;
					} catch (e) {
						if (!hasRetried) {
							riqtitLogger.debug({ msg: 'Error adding channel from Slack. Will retry in 1s.', err: e });
							// If first time trying to create channel fails, could be because of multiple messages received at the same time. Try again once after 1s.
							await sleep(1000);
							return (await this.findChannel(slackChannelID)) || this.addChannel(slackChannelID, true);
						}
						riqtitLogger.error({ msg: 'Error adding channel from Slack', err: e });
					}

					const roomUpdate = {
						ts: new Date(slackChannel.created * 1000),
					};

					let lastSetTopic = 0;
					if (slackChannel.topic && slackChannel.topic.value) {
						roomUpdate.topic = slackChannel.topic.value;
						lastSetTopic = slackChannel.topic.last_set;
					}

					if (slackChannel.purpose && slackChannel.purpose.value && slackChannel.purpose.last_set > lastSetTopic) {
						roomUpdate.topic = slackChannel.purpose.value;
					}
					await Rooms.addImportIds(slackChannel.riqtitId, slackChannel.id);
					slack.addSlackChannel(slackChannel.riqtitId, slackChannelID);
				}

				addedRoom = await Rooms.findOneById(slackChannel.riqtitId);
			}
		}

		if (!addedRoom) {
			riqtitLogger.debug('Channel not added');
		}
		return addedRoom;
	}

	async findUser(slackUserID) {
		const riqtitUser = await Users.findOneByImportId(slackUserID);
		if (riqtitUser && !this.userTags[slackUserID]) {
			this.userTags[slackUserID] = {
				slack: `<@${slackUserID}>`,
				riqtit: `@${riqtitUser.username}`,
			};
		}
		return riqtitUser;
	}

	async addUser(slackUserID) {
		riqtitLogger.debug({ msg: 'Adding Riqtit user from Slack', slackUserID });
		let addedUser;
		for await (const slack of this.slackAdapters) {
			if (addedUser) {
				return;
			}

			const user = await slack.slackAPI.getUser(slackUserID);
			if (user) {
				const riqtitUserData = user;
				const isBot = riqtitUserData.is_bot === true;
				const email = (riqtitUserData.profile && riqtitUserData.profile.email) || '';
				let existingRiqtitUser;
				if (!isBot) {
					existingRiqtitUser =
						(await Users.findOneByEmailAddress(email)) || (await Users.findOneByUsernameIgnoringCase(riqtitUserData.name));
				} else {
					existingRiqtitUser = await Users.findOneByUsernameIgnoringCase(riqtitUserData.name);
				}

				if (existingRiqtitUser) {
					riqtitUserData.riqtitId = existingRiqtitUser._id;
					riqtitUserData.name = existingRiqtitUser.username;
				} else {
					const newUser = {
						password: Random.id(),
						username: riqtitUserData.name,
					};

					if (!isBot && email) {
						newUser.email = email;
					}

					if (isBot) {
						newUser.joinDefaultChannels = false;
					}

					riqtitUserData.riqtitId = await Accounts.createUserAsync(newUser);
					const userUpdate = {
						utcOffset: riqtitUserData.tz_offset / 3600, // Slack's is -18000 which translates to Riqtit's after dividing by 3600,
						roles: isBot ? ['bot'] : ['user'],
					};

					if (riqtitUserData.profile && riqtitUserData.profile.real_name) {
						userUpdate.name = riqtitUserData.profile.real_name;
					}

					if (riqtitUserData.deleted) {
						userUpdate.active = false;
						userUpdate['services.resume.loginTokens'] = [];
					}

					await Users.updateOne({ _id: riqtitUserData.riqtitId }, { $set: userUpdate });

					const user = await Users.findOneById(riqtitUserData.riqtitId);

					let url = null;
					if (riqtitUserData.profile) {
						if (riqtitUserData.profile.image_original) {
							url = riqtitUserData.profile.image_original;
						} else if (riqtitUserData.profile.image_512) {
							url = riqtitUserData.profile.image_512;
						}
					}
					if (url) {
						try {
							await setUserAvatar(user, url, null, 'url');
						} catch (err) {
							riqtitLogger.debug({ msg: 'Error setting user avatar from Slack', err });
						}
					}
				}

				const importIds = [riqtitUserData.id];
				if (isBot && riqtitUserData.profile && riqtitUserData.profile.bot_id) {
					importIds.push(riqtitUserData.profile.bot_id);
				}
				await Users.addImportIds(riqtitUserData.riqtitId, importIds);
				if (!this.userTags[slackUserID]) {
					this.userTags[slackUserID] = {
						slack: `<@${slackUserID}>`,
						riqtit: `@${riqtitUserData.name}`,
					};
				}
				addedUser = await Users.findOneById(riqtitUserData.riqtitId);
			}
		}

		if (!addedUser) {
			riqtitLogger.debug('User not added');
		}

		return addedUser;
	}

	addAliasToMsg(riqtitUserName, riqtitMsgObj) {
		const aliasFormat = settings.get('SlackBridge_AliasFormat');
		if (aliasFormat) {
			const alias = this.util.format(aliasFormat, riqtitUserName);

			if (alias !== riqtitUserName) {
				riqtitMsgObj.alias = alias;
			}
		}

		return riqtitMsgObj;
	}

	async createAndSaveMessage(riqtitChannel, riqtitUser, slackMessage, riqtitMsgDataDefaults, isImporting, slack) {
		if (slackMessage.type === 'message') {
			let riqtitMsgObj = {};
			if (!_.isEmpty(slackMessage.subtype)) {
				riqtitMsgObj = await slack.processSubtypedMessage(riqtitChannel, riqtitUser, slackMessage, isImporting);
				if (!riqtitMsgObj) {
					return;
				}
			} else {
				riqtitMsgObj = {
					msg: await this.convertSlackMsgTxtToRiqtitTxtFormat(slackMessage.text),
					rid: riqtitChannel._id,
					u: {
						_id: riqtitUser._id,
						username: riqtitUser.username,
					},
				};

				this.addAliasToMsg(riqtitUser.username, riqtitMsgObj);
			}
			_.extend(riqtitMsgObj, riqtitMsgDataDefaults);
			if (slackMessage.edited) {
				riqtitMsgObj.editedAt = new Date(parseInt(slackMessage.edited.ts.split('.')[0]) * 1000);
			}
			riqtitMsgObj.slackTs = slackMessage.ts;
			if (slackMessage.thread_ts) {
				const tmessage = await Messages.findOneBySlackTs(slackMessage.thread_ts);
				if (tmessage) {
					riqtitMsgObj.tmid = tmessage._id;
				}
			}

			if (slackMessage.subtype === 'bot_message') {
				riqtitUser = await Users.findOneById('riqtit.bot', { projection: { username: 1 } });
			}

			if (slackMessage.pinned_to && slackMessage.pinned_to.indexOf(slackMessage.channel) !== -1) {
				riqtitMsgObj.pinned = true;
				riqtitMsgObj.pinnedAt = Date.now;
				riqtitMsgObj.pinnedBy = _.pick(riqtitUser, '_id', 'username');
			}
			if (slackMessage.subtype === 'bot_message') {
				setTimeout(async () => {
					if (slackMessage.bot_id && slackMessage.ts) {
						// Make sure that a message with the same bot_id and timestamp doesn't already exists
						const msg = await Messages.findOneBySlackBotIdAndSlackTs(slackMessage.bot_id, slackMessage.ts);
						if (!msg) {
							void sendMessage(riqtitUser, riqtitMsgObj, riqtitChannel, { upsert: true });
						}
					}
				}, 500);
			} else {
				riqtitLogger.debug('Send message to Riqtit');
				await sendMessage(riqtitUser, riqtitMsgObj, riqtitChannel, { upsert: true });
			}
		}
	}

	async convertSlackMsgTxtToRiqtitTxtFormat(slackMsgTxt) {
		const regex = /(?:<@)([a-zA-Z0-9]+)(?:\|.+)?(?:>)/g;
		if (!_.isEmpty(slackMsgTxt)) {
			slackMsgTxt = slackMsgTxt.replace(/<!everyone>/g, '@all');
			slackMsgTxt = slackMsgTxt.replace(/<!channel>/g, '@all');
			slackMsgTxt = slackMsgTxt.replace(/<!here>/g, '@here');
			slackMsgTxt = slackMsgTxt.replace(/&gt;/g, '>');
			slackMsgTxt = slackMsgTxt.replace(/&lt;/g, '<');
			slackMsgTxt = slackMsgTxt.replace(/&amp;/g, '&');
			slackMsgTxt = slackMsgTxt.replace(/:simple_smile:/g, ':smile:');
			slackMsgTxt = slackMsgTxt.replace(/:memo:/g, ':pencil:');
			slackMsgTxt = slackMsgTxt.replace(/:piggy:/g, ':pig:');
			slackMsgTxt = slackMsgTxt.replace(/:uk:/g, ':gb:');
			slackMsgTxt = slackMsgTxt.replace(/<(http[s]?:[^>]*)>/g, '$1');

			const promises = [];

			slackMsgTxt.replace(regex, async (match, userId) => {
				if (!this.userTags[userId]) {
					(await this.findUser(userId)) || (await this.addUser(userId)); // This adds userTags for the userId
				}
				const userTags = this.userTags[userId];
				if (userTags) {
					promises.push(slackMsgTxt.replace(userTags.slack, userTags.riqtit));
				}
			});

			const result = await Promise.all(promises);
			slackMsgTxt = slackMsgTxt.replace(regex, () => result.shift());
		} else {
			slackMsgTxt = '';
		}
		return slackMsgTxt;
	}
}
