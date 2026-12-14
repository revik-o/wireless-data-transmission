import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { TransferBridge } from '../bridge/transfer-bridge';
import { LanguagePicker } from '../localization/language-picker';
import { fakeSendFilesRequest } from './fake-send-files-request';

@Component({
  selector: 'wdt-placeholder-screen',
  imports: [LanguagePicker],
  templateUrl: './placeholder-screen.html',
  styleUrl: './placeholder-screen.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PlaceholderScreen {
  private readonly transferBridge = inject(TransferBridge);

  protected readonly sendFilesState = this.transferBridge.sendFilesState;
  protected readonly transferStatesFailure = this.transferBridge.transferStatesFailure;

  protected readonly transferSummary = computed(() => {
    const sendFilesState = this.sendFilesState();
    return sendFilesState.status === 'sent' ? sendFilesState.summary : undefined;
  });

  protected readonly transferStateType = computed(() => {
    const transferSummary = this.transferSummary();
    if (transferSummary === undefined) {
      return 'none';
    }
    return (
      this.transferBridge.transferStates().get(transferSummary.transferIdentifier)?.type ?? 'none'
    );
  });

  protected readonly sendFailureDetail = computed(() => {
    const sendFilesState = this.sendFilesState();
    return sendFilesState.status === 'failed' ? sendFilesState.error.detail : undefined;
  });

  protected startFakeTransfer(): void {
    void this.transferBridge.sendFiles(fakeSendFilesRequest);
  }
}
