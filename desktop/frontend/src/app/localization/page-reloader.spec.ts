import { DOCUMENT } from '@angular/common';
import { TestBed } from '@angular/core/testing';
import { PageReloader } from './page-reloader';

describe('PageReloader', () => {
  function createPageReloader(currentUrl: string): {
    pageReloader: PageReloader;
    replacedUrls: string[];
  } {
    const replacedUrls: string[] = [];
    const fakeDocument = {
      defaultView: {
        location: { href: currentUrl, replace: (url: string) => replacedUrls.push(url) },
      },
    };
    TestBed.configureTestingModule({ providers: [{ provide: DOCUMENT, useValue: fakeDocument }] });
    return { pageReloader: TestBed.inject(PageReloader), replacedUrls };
  }

  test('sets the language parameter and keeps the other parameters', () => {
    const { pageReloader, replacedUrls } = createPageReloader(
      'http://localhost:4200/?language=en&view=one',
    );

    pageReloader.reloadWithLanguage('uk');

    expect(replacedUrls).toEqual(['http://localhost:4200/?language=uk&view=one']);
  });

  test('adds the language parameter when the address has none', () => {
    const { pageReloader, replacedUrls } = createPageReloader('http://localhost:4200/');

    pageReloader.reloadWithLanguage('ru');

    expect(replacedUrls).toEqual(['http://localhost:4200/?language=ru']);
  });

  test('throws when the document has no window', () => {
    TestBed.configureTestingModule({
      providers: [{ provide: DOCUMENT, useValue: { defaultView: null } }],
    });
    const pageReloader = TestBed.inject(PageReloader);

    expect(() => pageReloader.reloadWithLanguage('en')).toThrow(
      'The page cannot be reloaded without a browser window',
    );
  });
});
