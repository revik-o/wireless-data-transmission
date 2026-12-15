import { Observable } from 'rxjs';
import { IpcListenSignal } from './ipc-listen-signal';

export type IpcArgument = Readonly<Record<string, unknown>>;

export interface IpcTransport {
  invoke<Result>(commandName: string, argument?: IpcArgument): Promise<Result>;
  listen<Payload>(eventName: string): Observable<Payload>;
  listenWithRegistration<Payload>(eventName: string): Observable<IpcListenSignal<Payload>>;
  stream<Message>(commandName: string, argument?: IpcArgument): Observable<Message>;
}
