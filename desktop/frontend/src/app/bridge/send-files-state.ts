import { TransferSummary } from './generated/ipc-contract';
import { IpcError } from './ipc-error';

export type SendFilesState =
  | { readonly status: 'idle' }
  | { readonly status: 'sending' }
  | { readonly status: 'sent'; readonly summary: TransferSummary }
  | { readonly status: 'failed'; readonly error: IpcError };
