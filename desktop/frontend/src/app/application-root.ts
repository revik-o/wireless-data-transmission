import { ChangeDetectionStrategy, Component } from '@angular/core';
import { PlaceholderScreen } from './placeholder/placeholder-screen';

@Component({
  selector: 'wdt-application-root',
  imports: [PlaceholderScreen],
  template: '<wdt-placeholder-screen />',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ApplicationRoot {}
