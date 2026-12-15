import { Injectable, inject } from '@angular/core';
import { BackendReadiness } from './generated/ipc-contract';
import { BrowserFakeIpcTransport } from './browser-fake-ipc-transport';
import { ipcCommandNames } from './ipc-command-names';

const readyBackend: BackendReadiness = { type: 'ready' };

@Injectable({ providedIn: 'root' })
export class FakeBackendReadinessScenario {
  private readonly browserFakeIpcTransport = inject(BrowserFakeIpcTransport);

  install(): void {
    this.browserFakeIpcTransport.respondTo(ipcCommandNames.getBackendReadiness, () => readyBackend);
  }
}
