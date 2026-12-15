import { Channel } from '@tauri-apps/api/core';
import { emit } from '@tauri-apps/api/event';
import { clearMocks, mockIPC } from '@tauri-apps/api/mocks';
import { firstValueFrom } from 'rxjs';
import { IpcError } from './ipc-error';
import { TauriIpcTransport } from './tauri-ipc-transport';

describe('TauriIpcTransport', () => {
  const tauriIpcTransport = new TauriIpcTransport();

  afterEach(() => {
    clearMocks();
  });

  test('invoke sends the command name and argument and returns the result', async () => {
    const receivedCalls: unknown[] = [];
    mockIPC((commandName, payload) => {
      receivedCalls.push({ commandName, payload });
      return { itemCount: 2 };
    });

    const result = await tauriIpcTransport.invoke<{ itemCount: number }>('send_files', {
      request: { peerFingerprint: 'abc' },
    });

    expect(result).toEqual({ itemCount: 2 });
    expect(receivedCalls).toEqual([
      { commandName: 'send_files', payload: { request: { peerFingerprint: 'abc' } } },
    ]);
  });

  test('invoke passes a request without optional fields on without adding null', async () => {
    const serializedPayloads: string[] = [];
    mockIPC((_commandName, payload) => {
      serializedPayloads.push(JSON.stringify(payload));
      return null;
    });

    await tauriIpcTransport.invoke('send_files', {
      request: { peerFingerprint: 'abc', filePaths: ['/one.txt'] },
    });

    expect(serializedPayloads).toEqual([
      '{"request":{"peerFingerprint":"abc","filePaths":["/one.txt"]}}',
    ]);
  });

  test('invoke surfaces a string rejection from Rust as an IpcError', async () => {
    mockIPC(() => {
      throw 'peerOffline';
    });

    const rejection = tauriIpcTransport.invoke('send_files');

    await expect(rejection).rejects.toBeInstanceOf(IpcError);
    await expect(rejection).rejects.toMatchObject({
      operationName: 'send_files',
      detail: 'peerOffline',
    });
  });

  test('listen delivers the payload of an event emitted by Rust', async () => {
    mockIPC(() => null, { shouldMockEvents: true });
    const received: unknown[] = [];
    const subscription = tauriIpcTransport
      .listen<{ transferIdentifier: string }>('transfer-state-changed')
      .subscribe((payload) => received.push(payload));
    await Promise.resolve();

    await emit('transfer-state-changed', { transferIdentifier: 'one' });
    subscription.unsubscribe();

    expect(received).toEqual([{ transferIdentifier: 'one' }]);
  });

  test('listenWithRegistration reports the registration before any event', async () => {
    mockIPC(() => null, { shouldMockEvents: true });
    const signals: unknown[] = [];
    const subscription = tauriIpcTransport
      .listenWithRegistration<number>('transfer-state-changed')
      .subscribe((signal) => signals.push(signal));

    await vi.waitFor(() => expect(signals).toEqual([{ kind: 'registered' }]));
    await emit('transfer-state-changed', 7);
    subscription.unsubscribe();

    expect(signals).toEqual([{ kind: 'registered' }, { kind: 'event', payload: 7 }]);
  });

  test('listen stops delivering after the subscription ends', async () => {
    mockIPC(() => null, { shouldMockEvents: true });
    const received: unknown[] = [];
    const subscription = tauriIpcTransport
      .listen('transfer-state-changed')
      .subscribe((payload) => received.push(payload));
    await Promise.resolve();
    subscription.unsubscribe();
    await Promise.resolve();

    await emit('transfer-state-changed', { transferIdentifier: 'late' });

    expect(received).toEqual([]);
  });

  test('listen reports a failed registration as an IpcError', async () => {
    mockIPC(
      () => {
        throw 'events unavailable';
      },
      { shouldMockEvents: false },
    );

    const rejection = firstValueFrom(tauriIpcTransport.listen('transfer-state-changed'));

    await expect(rejection).rejects.toMatchObject({
      name: 'IpcError',
      detail: 'events unavailable',
    });
  });

  function captureProgressChannel(): { current: Channel<number> | undefined } {
    const capturedChannel: { current: Channel<number> | undefined } = { current: undefined };
    mockIPC((commandName, payload) => {
      if (commandName === 'watch_transfer_progress') {
        capturedChannel.current = (payload as { messageChannel: Channel<number> }).messageChannel;
        capturedChannel.current.onmessage(1);
      }
      return null;
    });
    return capturedChannel;
  }

  test('stream delivers messages sent during the command and after the command resolved', async () => {
    const capturedChannel = captureProgressChannel();
    const received: number[] = [];
    let isCompleted = false;

    const subscription = tauriIpcTransport
      .stream<number>('watch_transfer_progress', { transferIdentifier: 'one' })
      .subscribe({
        next: (message) => received.push(message),
        complete: () => (isCompleted = true),
      });
    await tauriIpcTransport.invoke('flush');
    capturedChannel.current?.onmessage(2);
    subscription.unsubscribe();

    expect(received).toEqual([1, 2]);
    expect(isCompleted).toBe(false);
  });

  test('stream detaches the channel handler when the subscription ends', async () => {
    const capturedChannel = captureProgressChannel();
    const subscription = tauriIpcTransport.stream<number>('watch_transfer_progress').subscribe();
    await tauriIpcTransport.invoke('flush');
    const handlerWhileSubscribed = capturedChannel.current?.onmessage;

    subscription.unsubscribe();

    expect(handlerWhileSubscribed).toBeDefined();
    expect(capturedChannel.current?.onmessage).not.toBe(handlerWhileSubscribed);
  });

  test('stream fails with an IpcError when the command rejects', async () => {
    mockIPC(() => {
      throw 'unknown transfer';
    });

    const rejection = firstValueFrom(tauriIpcTransport.stream('watch_transfer_progress'));

    await expect(rejection).rejects.toMatchObject({
      name: 'IpcError',
      operationName: 'watch_transfer_progress',
      detail: 'unknown transfer',
    });
  });
});
