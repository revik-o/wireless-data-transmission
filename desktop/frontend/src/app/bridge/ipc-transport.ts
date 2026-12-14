import { Observable } from 'rxjs';

export type IpcArgument = Readonly<Record<string, unknown>>;

export interface IpcTransport {
  invoke<Result>(commandName: string, argument?: IpcArgument): Promise<Result>;
  listen<Payload>(eventName: string): Observable<Payload>;
  stream<Message>(commandName: string, argument?: IpcArgument): Observable<Message>;
}
