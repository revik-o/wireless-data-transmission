import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { LanguageSwitcher } from './language-switcher';
import { languageNativeNames } from './language-native-names';
import { SupportedLanguage, isSupportedLanguage, supportedLanguages } from './supported-language';

@Component({
  selector: 'wdt-language-picker',
  templateUrl: './language-picker.html',
  styleUrl: './language-picker.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class LanguagePicker {
  private readonly languageSwitcher = inject(LanguageSwitcher);

  protected readonly languages: readonly SupportedLanguage[] = supportedLanguages;
  protected readonly nativeNames = languageNativeNames;
  protected readonly currentLanguage = this.languageSwitcher.currentLanguage;

  protected selectLanguage(selectedValue: string): void {
    if (isSupportedLanguage(selectedValue)) {
      this.languageSwitcher.switchTo(selectedValue);
    }
  }
}
