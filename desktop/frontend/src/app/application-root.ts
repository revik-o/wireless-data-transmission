import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { StartupFailureView } from './startup/startup-failure-view';
import { StartupHandover } from './startup/startup-handover';
import { TitleBar } from './title-bar/title-bar';

@Component({
  selector: 'wdt-application-root',
  imports: [RouterOutlet, StartupFailureView, TitleBar],
  templateUrl: './application-root.html',
  styleUrl: './application-root.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ApplicationRoot {
  protected readonly startupHandover = inject(StartupHandover);

  private readonly readiness = this.startupHandover.readiness;

  protected readonly backendIsReady = computed(() => this.readiness().type === 'ready');

  protected readonly failureErrorCode = computed(() => {
    const readiness = this.readiness();
    return readiness.type === 'failed' ? readiness.errorCode : undefined;
  });
}
