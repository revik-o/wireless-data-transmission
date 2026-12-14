import { TestBed } from '@angular/core/testing';
import { BrowserFakeIpcTransport } from './browser-fake-ipc-transport';
import { FakeTransferScenario } from './fake-transfer-scenario';
import { TransferState, TransferSummary } from './generated/ipc-contract';
import { ipcCommandNames } from './ipc-command-names';
import { ipcEventNames } from './ipc-event-names';

describe('FakeTransferScenario', () => {
  test('send_files answers with a summary of the requested files and publishes the states in order', async () => {
    const browserFakeIpcTransport = TestBed.inject(BrowserFakeIpcTransport);
    const publishedStates: TransferState[] = [];
    browserFakeIpcTransport
      .listen<{ state: TransferState }>(ipcEventNames.transferStateChanged)
      .subscribe((transferStateChanged) => publishedStates.push(transferStateChanged.state));
    TestBed.inject(FakeTransferScenario).install();

    const summary = await browserFakeIpcTransport.invoke<TransferSummary>(
      ipcCommandNames.sendFiles,
      { request: { peerFingerprint: 'peer', filePaths: ['/a', '/b'] } },
    );

    expect(summary.itemCount).toBe(2);
    expect(publishedStates.map((state) => state.type)).toEqual([
      'queued',
      'inProgress',
      'completed',
    ]);
  });
});
