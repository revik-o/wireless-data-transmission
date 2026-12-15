import { WindowControls } from '../app/bridge/window-controls';

export class FakeWindowControls implements WindowControls {
  readonly requests: string[] = [];

  minimize(): Promise<void> {
    this.requests.push('minimize');
    return Promise.resolve();
  }

  toggleMaximize(): Promise<void> {
    this.requests.push('toggleMaximize');
    return Promise.resolve();
  }

  close(): Promise<void> {
    this.requests.push('close');
    return Promise.resolve();
  }
}
