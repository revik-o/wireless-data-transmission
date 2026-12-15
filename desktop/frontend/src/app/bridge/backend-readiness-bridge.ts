import { Injectable, Signal, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { catchError, from, mergeMap, of, scan } from 'rxjs';
import { advanceBackendReadiness } from './advance-backend-readiness';
import { BackendReadiness } from './generated/ipc-contract';
import { ipcCommandNames } from './ipc-command-names';
import { ipcEventNames } from './ipc-event-names';
import { ipcTransportToken } from './ipc-transport-token';

const startingReadiness: BackendReadiness = { type: 'starting' };
const unreachableBackendReadiness: BackendReadiness = {
  type: 'failed',
  errorCode: 'backendUnreachable',
};

@Injectable({ providedIn: 'root' })
export class BackendReadinessBridge {
  private readonly ipcTransport = inject(ipcTransportToken);

  readonly readiness: Signal<BackendReadiness> = toSignal(
    this.ipcTransport
      .listenWithRegistration<BackendReadiness>(ipcEventNames.backendReadinessChanged)
      .pipe(
        mergeMap((signal) =>
          signal.kind === 'event'
            ? of(signal.payload)
            : from(this.ipcTransport.invoke<BackendReadiness>(ipcCommandNames.getBackendReadiness)),
        ),
        catchError(() => of(unreachableBackendReadiness)),
        scan(advanceBackendReadiness, startingReadiness),
      ),
    { initialValue: startingReadiness },
  );
}
