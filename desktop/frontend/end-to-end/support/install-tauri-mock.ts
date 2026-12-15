import { Page } from '@playwright/test';

export type MockReadiness =
  | { readonly type: 'starting' }
  | { readonly type: 'ready' }
  | { readonly type: 'failed'; readonly errorCode: string };

export interface RecordedCall {
  readonly command: string;
  readonly argument: Record<string, unknown> | undefined;
}

interface TauriMockHandle {
  readonly calls: RecordedCall[];
  emitReadiness(readiness: MockReadiness): void;
}

function installMockInPage(initialReadiness: MockReadiness): void {
  const callbacks = new Map<number, (payload: unknown) => void>();
  const listenerIdentifiersByEvent = new Map<string, number[]>();
  const calls: RecordedCall[] = [];
  let currentReadiness = initialReadiness;
  let nextCallbackIdentifier = 1;

  function transformCallback(callback: (payload: unknown) => void): number {
    const callbackIdentifier = nextCallbackIdentifier;
    nextCallbackIdentifier += 1;
    callbacks.set(callbackIdentifier, callback);
    return callbackIdentifier;
  }

  function emit(eventName: string, payload: unknown): void {
    for (const listenerIdentifier of listenerIdentifiersByEvent.get(eventName) ?? []) {
      callbacks.get(listenerIdentifier)?.({ event: eventName, id: listenerIdentifier, payload });
    }
  }

  function invoke(command: string, argument?: Record<string, unknown>): Promise<unknown> {
    calls.push({ command, argument });
    if (command === 'get_backend_readiness') {
      return Promise.resolve(currentReadiness);
    }
    if (command === 'plugin:event|listen' && argument !== undefined) {
      const eventName = String(argument['event']);
      const handler = Number(argument['handler']);
      listenerIdentifiersByEvent.set(eventName, [
        ...(listenerIdentifiersByEvent.get(eventName) ?? []),
        handler,
      ]);
      return Promise.resolve(handler);
    }
    return Promise.resolve(null);
  }

  const handle: TauriMockHandle = {
    calls,
    emitReadiness(readiness) {
      currentReadiness = readiness;
      emit('backend-readiness-changed', readiness);
    },
  };

  Reflect.set(window, 'isTauri', true);
  Reflect.set(window, '__TAURI_INTERNALS__', {
    invoke,
    transformCallback,
    unregisterCallback: (callbackIdentifier: number) => callbacks.delete(callbackIdentifier),
    metadata: { currentWindow: { label: 'main' }, currentWebview: { label: 'main' } },
  });
  Reflect.set(window, '__TAURI_EVENT_PLUGIN_INTERNALS__', {
    unregisterListener: () => undefined,
  });
  Reflect.set(window, '__wdtTauriMock', handle);
}

export async function installTauriMock(page: Page, initialReadiness: MockReadiness): Promise<void> {
  await page.addInitScript(installMockInPage, initialReadiness);
}

export async function emitReadiness(page: Page, readiness: MockReadiness): Promise<void> {
  await page.evaluate((nextReadiness) => {
    const handle = Reflect.get(window, '__wdtTauriMock') as TauriMockHandle;
    handle.emitReadiness(nextReadiness);
  }, readiness);
}

export async function recordedCalls(page: Page): Promise<RecordedCall[]> {
  return page.evaluate(() => {
    const handle = Reflect.get(window, '__wdtTauriMock') as TauriMockHandle;
    return handle.calls.map((call) => ({ command: call.command, argument: call.argument }));
  });
}

export async function recordedMarks(page: Page): Promise<unknown[]> {
  const calls = await recordedCalls(page);
  return calls
    .filter((call) => call.command === 'report_frontend_startup_mark')
    .map((call) => call.argument?.['mark']);
}
