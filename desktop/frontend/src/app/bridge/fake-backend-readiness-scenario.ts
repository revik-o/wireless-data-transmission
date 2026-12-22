import { Injectable, inject } from '@angular/core';
import { BackendReadiness, ipcCommandNames } from './generated/ipc-contract';
import { BrowserFakeIpcTransport } from './browser-fake-ipc-transport';

const readyBackend: BackendReadiness = { type: 'ready' };

@Injectable({ providedIn: 'root' })
export class FakeBackendReadinessScenario {
  private readonly browserFakeIpcTransport = inject(BrowserFakeIpcTransport);

  install(): void {
    this.browserFakeIpcTransport.respondTo(ipcCommandNames.getBackendReadiness, () => readyBackend);
  }
}
