import { EnvironmentProviders, inject, makeEnvironmentProviders } from '@angular/core';
import { isTauri } from '@tauri-apps/api/core';
import { BrowserFakeIpcTransport } from './browser-fake-ipc-transport';
import { FakeBackendReadinessScenario } from './fake-backend-readiness-scenario';
import { FakeTransferScenario } from './fake-transfer-scenario';
import { IpcTransport } from './ipc-transport';
import { ipcTransportToken } from './ipc-transport-token';
import { TauriIpcTransport } from './tauri-ipc-transport';

function selectIpcTransport(): IpcTransport {
  if (isTauri()) {
    return inject(TauriIpcTransport);
  }
  inject(FakeTransferScenario).install();
  inject(FakeBackendReadinessScenario).install();
  return inject(BrowserFakeIpcTransport);
}

export function provideIpcTransport(): EnvironmentProviders {
  return makeEnvironmentProviders([{ provide: ipcTransportToken, useFactory: selectIpcTransport }]);
}
