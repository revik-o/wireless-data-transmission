import { EMPTY, Observable } from 'rxjs';
import { IpcListenSignal } from '../bridge/ipc-listen-signal';
import { IpcTransport } from '../bridge/ipc-transport';

export class DiscardingIpcTransport implements IpcTransport {
  invoke<Result>(): Promise<Result> {
    return Promise.resolve(undefined as Result);
  }

  listen<Payload>(): Observable<Payload> {
    return EMPTY;
  }

  listenWithRegistration<Payload>(): Observable<IpcListenSignal<Payload>> {
    return EMPTY;
  }

  stream<Message>(): Observable<Message> {
    return EMPTY;
  }
}
