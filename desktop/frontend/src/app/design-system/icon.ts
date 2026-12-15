import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { IconName, iconPaths } from './icon-paths';

@Component({
  selector: 'wdt-icon',
  templateUrl: './icon.html',
  styleUrl: './icon.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Icon {
  readonly name = input.required<IconName>();

  protected readonly pathData = computed(() => iconPaths[this.name()]);
}
