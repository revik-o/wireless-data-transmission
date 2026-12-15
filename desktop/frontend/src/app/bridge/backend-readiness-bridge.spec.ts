import { TestBed } from '@angular/core/testing';
import { Observable, Subject, throwError } from 'rxjs';
import { BackendReadinessBridge } from './backend-readiness-bridge';
import { BrowserFakeIpcTransport } from './browser-fake-ipc-transport';
import { BackendReadiness } from './generated/ipc-contract';
import { ipcCommandNames } from './ipc-command-names';
import { ipcEventNames } from './ipc-event-names';
import { IpcListenSignal } from './ipc-listen-signal';
import { ipcTransportToken } from './ipc-transport-token';

describe('BackendReadinessBridge', () => {
  let browserFakeIpcTransport: BrowserFakeIpcTransport;

  function createBridge(currentReadiness: BackendReadiness): BackendReadinessBridge {
    browserFakeIpcTransport = new BrowserFakeIpcTransport();
    browserFakeIpcTransport.respondTo(ipcCommandNames.getBackendReadiness, () => currentReadiness);
    TestBed.configureTestingModule({
      providers: [{ provide: ipcTransportToken, useValue: browserFakeIpcTransport }],
    });
    return TestBed.inject(BackendReadinessBridge);
  }

  test('starts as starting before the backend has answered', () => {
    const bridge = createBridge({ type: 'starting' });

    expect(bridge.readiness()).toEqual({ type: 'starting' });
  });

  test('takes the current state from the query command', async () => {
    const bridge = createBridge({ type: 'ready' });

    await vi.waitFor(() => expect(bridge.readiness()).toEqual({ type: 'ready' }));
  });

  test('moves from starting to ready when the change event arrives', () => {
    const bridge = createBridge({ type: 'starting' });

    browserFakeIpcTransport.publish(ipcEventNames.backendReadinessChanged, { type: 'ready' });

    expect(bridge.readiness()).toEqual({ type: 'ready' });
  });

  test('moves from starting to failed with the error code', () => {
    const bridge = createBridge({ type: 'starting' });

    browserFakeIpcTransport.publish(ipcEventNames.backendReadinessChanged, {
      type: 'failed',
      errorCode: 'nodeStartFailed',
    });

    expect(bridge.readiness()).toEqual({ type: 'failed', errorCode: 'nodeStartFailed' });
  });

  test('ignores a late starting answer after the ready event', () => {
    const bridge = createBridge({ type: 'starting' });
    browserFakeIpcTransport.publish(ipcEventNames.backendReadinessChanged, { type: 'ready' });
    browserFakeIpcTransport.publish(ipcEventNames.backendReadinessChanged, { type: 'starting' });

    expect(bridge.readiness()).toEqual({ type: 'ready' });
  });

  test('reports failed when the backend cannot be reached', () => {
    const failingTransport = {
      invoke: () => Promise.reject(new Error('no backend')),
      listen: (): Observable<never> => throwError(() => new Error('no backend')),
      listenWithRegistration: (): Observable<never> => throwError(() => new Error('no backend')),
      stream: (): Observable<never> => throwError(() => new Error('no backend')),
    };
    TestBed.configureTestingModule({
      providers: [{ provide: ipcTransportToken, useValue: failingTransport }],
    });

    const bridge = TestBed.inject(BackendReadinessBridge);

    expect(bridge.readiness()).toEqual({ type: 'failed', errorCode: 'backendUnreachable' });
  });

  describe('with a registration that completes late', () => {
    let signals: Subject<IpcListenSignal<BackendReadiness>>;
    let queryCount: number;

    function createBridgeWithLateRegistration(
      queryAnswer: BackendReadiness,
    ): BackendReadinessBridge {
      signals = new Subject<IpcListenSignal<BackendReadiness>>();
      queryCount = 0;
      TestBed.configureTestingModule({
        providers: [
          {
            provide: ipcTransportToken,
            useValue: {
              invoke: () => {
                queryCount += 1;
                return Promise.resolve(queryAnswer);
              },
              listen: () => signals.asObservable(),
              listenWithRegistration: () => signals.asObservable(),
              stream: (): Observable<never> => throwError(() => new Error('unused')),
            },
          },
        ],
      });
      return TestBed.inject(BackendReadinessBridge);
    }

    test('does not query the backend before the event registration has completed', async () => {
      const bridge = createBridgeWithLateRegistration({ type: 'starting' });
      await Promise.resolve();

      expect(queryCount).toBe(0);
      expect(bridge.readiness()).toEqual({ type: 'starting' });
    });

    test('reaches ready when ready is emitted before the registration completes and the query answers starting', async () => {
      const bridge = createBridgeWithLateRegistration({ type: 'starting' });

      signals.next({ kind: 'event', payload: { type: 'ready' } });
      signals.next({ kind: 'registered' });
      await vi.waitFor(() => expect(queryCount).toBe(1));

      expect(bridge.readiness()).toEqual({ type: 'ready' });
    });

    test('takes the state from the query once the registration has completed', async () => {
      const bridge = createBridgeWithLateRegistration({ type: 'ready' });

      signals.next({ kind: 'registered' });

      await vi.waitFor(() => expect(bridge.readiness()).toEqual({ type: 'ready' }));
    });
  });
});
