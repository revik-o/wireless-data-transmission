import { ChangeDetectionStrategy, Component, afterNextRender, inject } from '@angular/core';
import { Icon } from '../design-system/icon';
import { LogoMark } from '../design-system/logo-mark';
import { windowControlsToken } from '../bridge/window-controls';
import { startupReporterToken } from '../startup/startup-reporter';

const primaryMouseButton = 0;
const doubleClickDetail = 2;

@Component({
  selector: 'wdt-title-bar',
  imports: [Icon, LogoMark],
  templateUrl: './title-bar.html',
  styleUrl: './title-bar.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class TitleBar {
  private readonly windowControls = inject(windowControlsToken);

  protected readonly productAbbreviation = 'WDT';

  constructor() {
    const startupReporter = inject(startupReporterToken);
    afterNextRender(() => startupReporter.reportMark('titleBarRendered'));
  }

  protected minimize(): void {
    void this.windowControls.minimize();
  }

  protected toggleMaximize(): void {
    void this.windowControls.toggleMaximize();
  }

  protected close(): void {
    void this.windowControls.close();
  }

  protected handleMouseDown(mouseEvent: MouseEvent): void {
    const isDoubleClickOnBar =
      mouseEvent.button === primaryMouseButton &&
      mouseEvent.detail === doubleClickDetail &&
      !(mouseEvent.target instanceof Element && mouseEvent.target.closest('button') !== null);
    if (isDoubleClickOnBar) {
      mouseEvent.stopPropagation();
      mouseEvent.preventDefault();
      this.toggleMaximize();
    }
  }
}
