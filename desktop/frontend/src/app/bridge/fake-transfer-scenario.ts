import { Injectable, inject } from '@angular/core';
import { SendFilesRequest, TransferState, TransferSummary } from './generated/ipc-contract';
import { BrowserFakeIpcTransport } from './browser-fake-ipc-transport';
import { ipcCommandNames } from './ipc-command-names';
import { ipcEventNames } from './ipc-event-names';

const fakeTransferIdentifier = 'fake-transfer';
const fakeBytesPerFile = 1_048_576;

@Injectable({ providedIn: 'root' })
export class FakeTransferScenario {
  private readonly browserFakeIpcTransport = inject(BrowserFakeIpcTransport);

  install(): void {
    this.browserFakeIpcTransport.respondTo(ipcCommandNames.sendFiles, (argument) =>
      this.sendFiles(argument['request'] as SendFilesRequest),
    );
  }

  private sendFiles(sendFilesRequest: SendFilesRequest): TransferSummary {
    const totalBytes = sendFilesRequest.filePaths.length * fakeBytesPerFile;
    const stateSequence: readonly TransferState[] = [
      { type: 'queued' },
      { type: 'inProgress', transferredBytes: totalBytes / 2, totalBytes },
      { type: 'completed' },
    ];
    for (const state of stateSequence) {
      this.browserFakeIpcTransport.publish(ipcEventNames.transferStateChanged, {
        transferIdentifier: fakeTransferIdentifier,
        state,
      });
    }
    return {
      transferIdentifier: fakeTransferIdentifier,
      itemCount: sendFilesRequest.filePaths.length,
      totalBytes,
    };
  }
}
