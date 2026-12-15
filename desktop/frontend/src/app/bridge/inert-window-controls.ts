import { Injectable } from '@angular/core';
import { WindowControls } from './window-controls';

@Injectable({ providedIn: 'root' })
export class InertWindowControls implements WindowControls {
  minimize(): Promise<void> {
    return Promise.resolve();
  }

  toggleMaximize(): Promise<void> {
    return Promise.resolve();
  }

  close(): Promise<void> {
    return Promise.resolve();
  }
}
