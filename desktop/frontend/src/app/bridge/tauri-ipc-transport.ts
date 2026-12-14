import { Injectable } from '@angular/core';
import { Channel, invoke } from '@tauri-apps/api/core';
import { listen } from '@tauri-apps/api/event';
import { Observable } from 'rxjs';
import { IpcArgument, IpcTransport } from './ipc-transport';
import { IpcError } from './ipc-error';

@Injectable({ providedIn: 'root' })
export class TauriIpcTransport implements IpcTransport {
  async invoke<Result>(commandName: string, argument: IpcArgument = {}): Promise<Result> {
    try {
      return await invoke<Result>(commandName, { ...argument });
    } catch (cause) {
      throw IpcError.fromCause(commandName, cause);
    }
  }

  listen<Payload>(eventName: string): Observable<Payload> {
    return new Observable<Payload>((subscriber) => {
      const unlistenRegistration = listen<Payload>(eventName, (event) =>
        subscriber.next(event.payload),
      );
      unlistenRegistration.catch((cause) => subscriber.error(IpcError.fromCause(eventName, cause)));
      return () => {
        void unlistenRegistration.then(
          (unlisten) => unlisten(),
          () => undefined,
        );
      };
    });
  }

  stream<Message>(commandName: string, argument: IpcArgument = {}): Observable<Message> {
    return new Observable<Message>((subscriber) => {
      const messageChannel = new Channel<Message>((message) => subscriber.next(message));
      invoke(commandName, { ...argument, messageChannel }).catch((cause) =>
        subscriber.error(IpcError.fromCause(commandName, cause)),
      );
      return () => {
        messageChannel.onmessage = () => undefined;
      };
    });
  }
}
