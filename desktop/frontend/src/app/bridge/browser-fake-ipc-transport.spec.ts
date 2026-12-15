import { firstValueFrom, of, toArray } from 'rxjs';
import { BrowserFakeIpcTransport } from './browser-fake-ipc-transport';
import { IpcError } from './ipc-error';

describe('BrowserFakeIpcTransport', () => {
  let browserFakeIpcTransport: BrowserFakeIpcTransport;

  beforeEach(() => {
    browserFakeIpcTransport = new BrowserFakeIpcTransport();
  });

  test('invoke returns what the registered handler returns for the argument', async () => {
    browserFakeIpcTransport.respondTo('double', (argument) => Number(argument['value']) * 2);

    const result = await browserFakeIpcTransport.invoke<number>('double', { value: 21 });

    expect(result).toBe(42);
  });

  test('invoke rejects with an IpcError for a command without a handler', async () => {
    await expect(browserFakeIpcTransport.invoke('missing')).rejects.toMatchObject({
      name: 'IpcError',
      operationName: 'missing',
      detail: 'unknown command',
    });
  });

  test('invoke converts a failing handler into an IpcError that keeps the detail', async () => {
    browserFakeIpcTransport.respondTo('explode', () => {
      throw new Error('disk full');
    });

    const rejection = browserFakeIpcTransport.invoke('explode');

    await expect(rejection).rejects.toBeInstanceOf(IpcError);
    await expect(rejection).rejects.toMatchObject({ detail: 'disk full' });
  });

  test('listen delivers published payloads in order', () => {
    const received: number[] = [];
    browserFakeIpcTransport
      .listen<number>('numbers')
      .subscribe((payload) => received.push(payload));

    browserFakeIpcTransport.publish('numbers', 1);
    browserFakeIpcTransport.publish('numbers', 2);

    expect(received).toEqual([1, 2]);
  });

  test('listenWithRegistration reports the registration first and then the payloads', () => {
    const received: unknown[] = [];
    browserFakeIpcTransport
      .listenWithRegistration<number>('numbers')
      .subscribe((signal) => received.push(signal));

    browserFakeIpcTransport.publish('numbers', 1);

    expect(received).toEqual([{ kind: 'registered' }, { kind: 'event', payload: 1 }]);
  });

  test('listen only delivers payloads of the requested event', () => {
    const received: number[] = [];
    browserFakeIpcTransport.listen<number>('first').subscribe((payload) => received.push(payload));

    browserFakeIpcTransport.publish('second', 2);
    browserFakeIpcTransport.publish('first', 1);

    expect(received).toEqual([1]);
  });

  test('listen receives an error raised by failEvent and later listeners start fresh', () => {
    const failures: unknown[] = [];
    browserFakeIpcTransport.listen('events').subscribe({ error: (cause) => failures.push(cause) });
    const laterPayloads: unknown[] = [];

    browserFakeIpcTransport.failEvent('events', 'channel lost');
    browserFakeIpcTransport.listen('events').subscribe((payload) => laterPayloads.push(payload));
    browserFakeIpcTransport.publish('events', 'again');

    expect(failures).toEqual(['channel lost']);
    expect(laterPayloads).toEqual(['again']);
  });

  test('stream emits what the registered producer emits', async () => {
    browserFakeIpcTransport.respondToStream('progress', () => of('a', 'b'));

    const messages = await firstValueFrom(
      browserFakeIpcTransport.stream<string>('progress').pipe(toArray()),
    );

    expect(messages).toEqual(['a', 'b']);
  });

  test('stream fails with an IpcError for a command without a producer', async () => {
    await expect(firstValueFrom(browserFakeIpcTransport.stream('missing'))).rejects.toMatchObject({
      name: 'IpcError',
      detail: 'unknown command',
    });
  });
});
