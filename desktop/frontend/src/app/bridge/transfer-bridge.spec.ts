import { TestBed } from '@angular/core/testing';
import { firstValueFrom, of, toArray } from 'rxjs';
import { BrowserFakeIpcTransport } from './browser-fake-ipc-transport';
import {
  SendFilesRequest,
  TransferProgressMessage,
  TransferSummary,
} from './generated/ipc-contract';
import { ipcCommandNames } from './ipc-command-names';
import { ipcEventNames } from './ipc-event-names';
import { ipcTransportToken } from './ipc-transport-token';
import { TransferBridge } from './transfer-bridge';

const sendFilesRequest: SendFilesRequest = {
  peerFingerprint: 'peer-one',
  filePaths: ['/one.txt', '/two.txt'],
};

const transferSummary: TransferSummary = {
  transferIdentifier: 'transfer-one',
  itemCount: 2,
  totalBytes: 2048,
};

describe('TransferBridge', () => {
  let browserFakeIpcTransport: BrowserFakeIpcTransport;

  function createTransferBridge(): TransferBridge {
    browserFakeIpcTransport = new BrowserFakeIpcTransport();
    TestBed.configureTestingModule({
      providers: [{ provide: ipcTransportToken, useValue: browserFakeIpcTransport }],
    });
    return TestBed.inject(TransferBridge);
  }

  test('starts idle before any request', () => {
    const transferBridge = createTransferBridge();

    expect(transferBridge.sendFilesState()).toEqual({ status: 'idle' });
  });

  test('sendFiles invokes send_files with the request and stores the summary', async () => {
    const transferBridge = createTransferBridge();
    const receivedArguments: unknown[] = [];
    browserFakeIpcTransport.respondTo(ipcCommandNames.sendFiles, (argument) => {
      receivedArguments.push(argument);
      return transferSummary;
    });

    await transferBridge.sendFiles(sendFilesRequest);

    expect(receivedArguments).toEqual([{ request: sendFilesRequest }]);
    expect(transferBridge.sendFilesState()).toEqual({ status: 'sent', summary: transferSummary });
  });

  test('sendFiles sends a request without displayTitle with the key omitted and never null', async () => {
    const transferBridge = createTransferBridge();
    const serializedArguments: string[] = [];
    browserFakeIpcTransport.respondTo(ipcCommandNames.sendFiles, (argument) => {
      serializedArguments.push(JSON.stringify(argument));
      return transferSummary;
    });

    await transferBridge.sendFiles(sendFilesRequest);

    expect(serializedArguments).toEqual([
      '{"request":{"peerFingerprint":"peer-one","filePaths":["/one.txt","/two.txt"]}}',
    ]);
    expect(serializedArguments[0]).not.toContain('displayTitle');
    expect(serializedArguments[0]).not.toContain('null');
  });

  test('sendFiles keeps displayTitle when the caller provides one', async () => {
    const transferBridge = createTransferBridge();
    const receivedArguments: unknown[] = [];
    browserFakeIpcTransport.respondTo(ipcCommandNames.sendFiles, (argument) => {
      receivedArguments.push(argument);
      return transferSummary;
    });

    await transferBridge.sendFiles({ ...sendFilesRequest, displayTitle: 'Holiday photos' });

    expect(receivedArguments).toEqual([
      { request: { ...sendFilesRequest, displayTitle: 'Holiday photos' } },
    ]);
  });

  test('sendFiles reports sending while the command is pending', async () => {
    const transferBridge = createTransferBridge();
    let finishCommand: (summary: TransferSummary) => void = () => undefined;
    browserFakeIpcTransport.respondTo(
      ipcCommandNames.sendFiles,
      () => new Promise<TransferSummary>((resolve) => (finishCommand = resolve)),
    );

    const pending = transferBridge.sendFiles(sendFilesRequest);
    const stateWhilePending = transferBridge.sendFilesState();
    finishCommand(transferSummary);
    await pending;

    expect(stateWhilePending).toEqual({ status: 'sending' });
  });

  test('an error from invoke becomes the failed state with the error detail', async () => {
    const transferBridge = createTransferBridge();
    browserFakeIpcTransport.respondTo(ipcCommandNames.sendFiles, () => {
      throw 'peerOffline';
    });

    await transferBridge.sendFiles(sendFilesRequest);

    const state = transferBridge.sendFilesState();
    expect(state.status).toBe('failed');
    expect(state.status === 'failed' && state.error.detail).toBe('peerOffline');
    expect(state.status === 'failed' && state.error.operationName).toBe(ipcCommandNames.sendFiles);
  });

  test('an unknown command surfaces as the failed state and never as a rejected promise', async () => {
    const transferBridge = createTransferBridge();

    await expect(transferBridge.sendFiles(sendFilesRequest)).resolves.toBeUndefined();

    expect(transferBridge.sendFilesState().status).toBe('failed');
  });

  test('a transfer state event updates the state of that transfer', () => {
    const transferBridge = createTransferBridge();

    browserFakeIpcTransport.publish(ipcEventNames.transferStateChanged, {
      transferIdentifier: 'transfer-one',
      state: { type: 'queued' },
    });
    browserFakeIpcTransport.publish(ipcEventNames.transferStateChanged, {
      transferIdentifier: 'transfer-two',
      state: { type: 'completed' },
    });
    browserFakeIpcTransport.publish(ipcEventNames.transferStateChanged, {
      transferIdentifier: 'transfer-one',
      state: { type: 'inProgress', transferredBytes: 10, totalBytes: 20 },
    });

    expect(transferBridge.transferStates().get('transfer-one')).toEqual({
      type: 'inProgress',
      transferredBytes: 10,
      totalBytes: 20,
    });
    expect(transferBridge.transferStates().get('transfer-two')).toEqual({ type: 'completed' });
  });

  test('a failure of the state event stream is exposed as an error state and keeps the last states', () => {
    const transferBridge = createTransferBridge();
    browserFakeIpcTransport.publish(ipcEventNames.transferStateChanged, {
      transferIdentifier: 'transfer-one',
      state: { type: 'queued' },
    });

    browserFakeIpcTransport.failEvent(ipcEventNames.transferStateChanged, 'channel lost');

    expect(transferBridge.transferStatesFailure()?.detail).toBe('channel lost');
    expect(transferBridge.transferStates().get('transfer-one')).toEqual({ type: 'queued' });
  });

  test('watchProgress passes the identifier and delivers the progress messages', async () => {
    const transferBridge = createTransferBridge();
    const receivedArguments: unknown[] = [];
    const progressMessages: readonly TransferProgressMessage[] = [
      {
        transferIdentifier: 'transfer-one',
        transferredBytes: 1,
        totalBytes: 4,
        speedBytesPerSecond: 1,
      },
      {
        transferIdentifier: 'transfer-one',
        transferredBytes: 4,
        totalBytes: 4,
        speedBytesPerSecond: 2,
      },
    ];
    browserFakeIpcTransport.respondToStream(ipcCommandNames.watchTransferProgress, (argument) => {
      receivedArguments.push(argument);
      return of(...progressMessages);
    });

    const received = await firstValueFrom(
      transferBridge.watchProgress('transfer-one').pipe(toArray()),
    );

    expect(receivedArguments).toEqual([{ transferIdentifier: 'transfer-one' }]);
    expect(received.map((message) => message.transferredBytes)).toEqual([1, 4]);
  });

  test('watchProgress fails with an IpcError when the engine does not know the command', async () => {
    const transferBridge = createTransferBridge();

    await expect(
      firstValueFrom(transferBridge.watchProgress('transfer-one')),
    ).rejects.toMatchObject({
      name: 'IpcError',
    });
  });
});
