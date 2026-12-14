import { IpcError } from './ipc-error';

describe('IpcError', () => {
  test('uses a string cause as the detail', () => {
    const ipcError = IpcError.fromCause('send_files', 'peer refused');

    expect(ipcError.detail).toBe('peer refused');
    expect(ipcError.operationName).toBe('send_files');
    expect(ipcError.message).toBe('send_files: peer refused');
  });

  test('uses the message of an Error cause as the detail and keeps the cause', () => {
    const cause = new Error('socket closed');

    const ipcError = IpcError.fromCause('send_files', cause);

    expect(ipcError.detail).toBe('socket closed');
    expect(ipcError.cause).toBe(cause);
  });

  test('serializes an object cause as JSON so the error code stays visible', () => {
    const ipcError = IpcError.fromCause('send_files', { code: 'peerOffline' });

    expect(ipcError.detail).toBe('{"code":"peerOffline"}');
  });

  test('falls back to String for a cause that JSON cannot serialize', () => {
    const circularCause: Record<string, unknown> = {};
    circularCause['self'] = circularCause;

    expect(IpcError.fromCause('send_files', circularCause).detail).toBe('[object Object]');
    expect(IpcError.fromCause('send_files', 10n).detail).toBe('10');
  });

  test('returns an existing IpcError unchanged', () => {
    const original = new IpcError('send_files', 'unknown command');

    expect(IpcError.fromCause('other', original)).toBe(original);
  });
});
