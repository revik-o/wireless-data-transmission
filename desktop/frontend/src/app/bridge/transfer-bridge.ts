import { Injectable, Signal, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { EMPTY, Observable, catchError, scan } from 'rxjs';
import {
  SendFilesRequest,
  TransferProgressMessage,
  TransferState,
  TransferStateChanged,
  TransferSummary,
} from './generated/ipc-contract';
import { ipcCommandNames } from './ipc-command-names';
import { IpcError } from './ipc-error';
import { ipcEventNames } from './ipc-event-names';
import { ipcTransportToken } from './ipc-transport-token';
import { SendFilesState } from './send-files-state';

@Injectable({ providedIn: 'root' })
export class TransferBridge {
  private readonly ipcTransport = inject(ipcTransportToken);
  private readonly mutableSendFilesState = signal<SendFilesState>({ status: 'idle' });
  private readonly mutableTransferStatesFailure = signal<IpcError | undefined>(undefined);

  readonly sendFilesState = this.mutableSendFilesState.asReadonly();
  readonly transferStatesFailure = this.mutableTransferStatesFailure.asReadonly();

  readonly transferStates: Signal<ReadonlyMap<string, TransferState>> = toSignal(
    this.ipcTransport.listen<TransferStateChanged>(ipcEventNames.transferStateChanged).pipe(
      scan(
        (transferStates, transferStateChanged) =>
          new Map(transferStates).set(
            transferStateChanged.transferIdentifier,
            transferStateChanged.state,
          ),
        new Map<string, TransferState>(),
      ),
      catchError((cause) => {
        this.mutableTransferStatesFailure.set(
          IpcError.fromCause(ipcEventNames.transferStateChanged, cause),
        );
        return EMPTY;
      }),
    ),
    { initialValue: new Map<string, TransferState>() },
  );

  async sendFiles(sendFilesRequest: SendFilesRequest): Promise<void> {
    this.mutableSendFilesState.set({ status: 'sending' });
    try {
      const summary = await this.ipcTransport.invoke<TransferSummary>(ipcCommandNames.sendFiles, {
        request: sendFilesRequest,
      });
      this.mutableSendFilesState.set({ status: 'sent', summary });
    } catch (cause) {
      this.mutableSendFilesState.set({
        status: 'failed',
        error: IpcError.fromCause(ipcCommandNames.sendFiles, cause),
      });
    }
  }

  watchProgress(transferIdentifier: string): Observable<TransferProgressMessage> {
    return this.ipcTransport.stream<TransferProgressMessage>(
      ipcCommandNames.watchTransferProgress,
      { transferIdentifier },
    );
  }
}
