import { DOCUMENT } from '@angular/common';
import { Injectable, inject } from '@angular/core';
import { startupSplashElements, startupSplashFadeMilliseconds } from './startup-splash-elements';

@Injectable({ providedIn: 'root' })
export class StartupSplash {
  private readonly document = inject(DOCUMENT);

  showStatus(text: string): void {
    const statusElement = this.document.getElementById(startupSplashElements.status);
    if (statusElement !== null) {
      statusElement.textContent = text;
    }
  }

  dismiss(): Promise<void> {
    const splashElement = this.document.getElementById(startupSplashElements.splash);
    if (splashElement === null) {
      return Promise.resolve();
    }
    if (this.prefersReducedMotion()) {
      splashElement.remove();
      return Promise.resolve();
    }
    splashElement.dataset['state'] = 'dismissing';
    return new Promise((resolve) => {
      setTimeout(() => {
        splashElement.remove();
        resolve();
      }, startupSplashFadeMilliseconds);
    });
  }

  private prefersReducedMotion(): boolean {
    return (
      this.document.defaultView?.matchMedia('(prefers-reduced-motion: reduce)').matches ?? false
    );
  }
}
