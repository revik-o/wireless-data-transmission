import { EnvironmentProviders, inject, makeEnvironmentProviders } from '@angular/core';
import { isTauri } from '@tauri-apps/api/core';
import { InertWindowControls } from './inert-window-controls';
import { TauriWindowControls } from './tauri-window-controls';
import { WindowControls, windowControlsToken } from './window-controls';

function selectWindowControls(): WindowControls {
  return isTauri() ? inject(TauriWindowControls) : inject(InertWindowControls);
}

export function provideWindowControls(): EnvironmentProviders {
  return makeEnvironmentProviders([
    { provide: windowControlsToken, useFactory: selectWindowControls },
  ]);
}
