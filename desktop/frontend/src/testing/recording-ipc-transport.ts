import { BrowserFakeIpcTransport } from '../app/bridge/browser-fake-ipc-transport';
import { IpcArgument } from '../app/bridge/ipc-transport';

export interface RecordedInvocation {
  readonly commandName: string;
  readonly argument: IpcArgument;
}

export class RecordingIpcTransport extends BrowserFakeIpcTransport {
  readonly invocations: RecordedInvocation[] = [];

  override invoke<Result>(commandName: string, argument: IpcArgument = {}): Promise<Result> {
    this.invocations.push({ commandName, argument });
    return super.invoke<Result>(commandName, argument);
  }

  invocationsOf(commandName: string): readonly RecordedInvocation[] {
    return this.invocations.filter((invocation) => invocation.commandName === commandName);
  }
}
