import { LOCALE_ID } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { LanguagePicker } from './language-picker';
import { PageReloader } from './page-reloader';

describe('LanguagePicker', () => {
  const reloadedLanguages: string[] = [];

  async function render(localeIdentifier: string): Promise<HTMLElement> {
    reloadedLanguages.length = 0;
    TestBed.configureTestingModule({
      providers: [
        { provide: LOCALE_ID, useValue: localeIdentifier },
        {
          provide: PageReloader,
          useValue: { reloadWithLanguage: (language: string) => reloadedLanguages.push(language) },
        },
      ],
    });
    const fixture = TestBed.createComponent(LanguagePicker);
    await fixture.whenStable();
    return fixture.nativeElement as HTMLElement;
  }

  test('lists every language under its own name with the current one selected', async () => {
    const element = await render('uk');

    const select = element.querySelector('select') as HTMLSelectElement;

    expect(Array.from(select.options, (option) => option.textContent.trim())).toEqual([
      'English',
      'Русский',
      'Українська',
    ]);
    expect(select.value).toBe('uk');
  });

  test('has an accessible name from its label', async () => {
    const element = await render('en');

    const label = element.querySelector('label') as HTMLLabelElement;

    expect(label.control).toBe(element.querySelector('select'));
  });

  test('choosing a language reloads the page with that language', async () => {
    const element = await render('en');
    const select = element.querySelector('select') as HTMLSelectElement;

    select.value = 'ru';
    select.dispatchEvent(new Event('change'));

    expect(reloadedLanguages).toEqual(['ru']);
  });
});
