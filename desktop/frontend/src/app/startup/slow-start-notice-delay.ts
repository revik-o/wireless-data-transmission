import { InjectionToken } from '@angular/core';

export const slowStartNoticeDelayMilliseconds = new InjectionToken<number>(
  'SlowStartNoticeDelayMilliseconds',
  { providedIn: 'root', factory: () => 3_000 },
);
