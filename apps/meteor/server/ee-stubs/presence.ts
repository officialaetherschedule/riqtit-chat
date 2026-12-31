// Riqtit CE: no-op stub replacing Rocket.Chat EE module "@rocket.chat/presence"
import { ServiceClassInternal } from '@rocket.chat/core-services';
import type { IUser, UserStatus } from '@rocket.chat/core-typings';

export class Presence extends ServiceClassInternal {
	protected name = 'presence';

	public async newConnection(
		uid: string | undefined,
		session: string | undefined,
		_nodeId: string,
	): Promise<{ uid: string; connectionId: string } | undefined> {
		return uid && session ? { uid, connectionId: session } : undefined;
	}

	public async removeConnection(
		_uid: string | undefined,
		_session: string | undefined,
		_nodeId: string,
	): Promise<{ uid: string; session: string } | undefined> {
		return undefined;
	}

	public async updateConnection(uid: string, connectionId: string): Promise<{ uid: string; connectionId: string } | undefined> {
		return { uid, connectionId };
	}

	public async removeLostConnections(_nodeID: string): Promise<string[]> {
		return [];
	}

	public async setStatus(_userId: string, _status: UserStatus, _statusText?: string, _statusExpiresAt?: Date): Promise<boolean> {
		return false;
	}

	public async setActiveState(
		_userId: string,
		_newState: Pick<IUser, 'statusDefault' | 'statusSource' | 'statusText' | 'statusExpiresAt' | 'statusId'>,
	): Promise<boolean> {
		return false;
	}

	public async endActiveState(_userId: string, _statusId?: string): Promise<boolean> {
		return false;
	}

	public async clearActiveState(_userId: string): Promise<boolean> {
		return false;
	}

	public async setConnectionStatus(_uid: string, _status: UserStatus, _session: string): Promise<boolean> {
		return false;
	}

	public toggleBroadcast(_enabled: boolean): void {}

	public getConnectionCount(): { current: number; max: number } {
		return { current: 0, max: 0 };
	}

	public getPeakConnections(_reset?: boolean): number {
		return 0;
	}

	public resetPeakConnections(): void {}
}
