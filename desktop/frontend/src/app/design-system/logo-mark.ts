import { ChangeDetectionStrategy, Component } from '@angular/core';

@Component({
  selector: 'wdt-logo-mark',
  templateUrl: './logo-mark.html',
  styleUrl: './logo-mark.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class LogoMark {
  protected readonly glyphPath = 'M12.5 8L8.5 13.25H11.5L11 17L15 11.75H12L12.5 8Z';
}
