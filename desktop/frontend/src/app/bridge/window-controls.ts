import { InjectionToken } from '@angular/core';

export interface WindowControls {
  minimize(): Promise<void>;
  toggleMaximize(): Promise<void>;
  close(): Promise<void>;
}

export const windowControlsToken = new InjectionToken<WindowControls>('WindowControls');
