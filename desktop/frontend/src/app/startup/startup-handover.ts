import { Injectable, Injector, Signal, afterNextRender, effect, inject } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { map, of, startWith, switchMap, timer } from 'rxjs';
import { BackendReadinessBridge } from '../bridge/backend-readiness-bridge';
import { slowStartNoticeDelayMilliseconds } from './slow-start-notice-delay';
import { StartupSplash } from './startup-splash';
import { startupReporterToken } from './startup-reporter';

@Injectable({ providedIn: 'root' })
export class StartupHandover {
  private readonly injector = inject(Injector);
  private readonly startupSplash = inject(StartupSplash);
  private readonly startupReporter = inject(startupReporterToken);
  private firstScreenHandled = false;
  private readonly slowStartNoticeDelay = inject(slowStartNoticeDelayMilliseconds);

  readonly readiness = inject(BackendReadinessBridge).readiness;

  private readonly slowStartNoticeVisible: Signal<boolean> = toSignal(
    toObservable(this.readiness).pipe(
      switchMap((readiness) =>
        readiness.type === 'starting'
          ? timer(this.slowStartNoticeDelay).pipe(
              map(() => true),
              startWith(false),
            )
          : of(false),
      ),
    ),
    { initialValue: false },
  );

  constructor() {
    effect(() => {
      this.startupSplash.showStatus(
        this.slowStartNoticeVisible() ? $localize`:@@startingNotice:Starting…` : '',
      );
    });
  }

  firstScreenActivated(): void {
    if (this.firstScreenHandled) {
      return;
    }
    this.firstScreenHandled = true;
    afterNextRender(
      () => {
        void this.startupSplash
          .dismiss()
          .then(() => this.startupReporter.reportMark('mainInterfaceInteractive'));
      },
      { injector: this.injector },
    );
  }

  failureViewActivated(): void {
    afterNextRender(
      () => {
        void this.startupSplash.dismiss();
      },
      { injector: this.injector },
    );
  }
}
