import { ChangeDetectionStrategy, Component, OnInit, inject, input } from '@angular/core';
import { windowControlsToken } from '../bridge/window-controls';
import { StartupHandover } from './startup-handover';

@Component({
  selector: 'wdt-startup-failure-view',
  templateUrl: './startup-failure-view.html',
  styleUrl: './startup-failure-view.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StartupFailureView implements OnInit {
  private readonly windowControls = inject(windowControlsToken);
  private readonly startupHandover = inject(StartupHandover);

  readonly errorCode = input.required<string>();

  ngOnInit(): void {
    this.startupHandover.failureViewActivated();
  }

  protected closeApplication(): void {
    void this.windowControls.close();
  }
}
