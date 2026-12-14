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

  test('drops the language parameter so the stored language wins after the reload', () => {
    const { pageReloader, replacedUrls } = createPageReloader(
      'http://localhost:4200/?language=en&view=one',
    );

    pageReloader.reloadWithoutLanguageParameter();

    expect(replacedUrls).toEqual(['http://localhost:4200/?view=one']);
  });

  test('reloads the same address when there is no language parameter', () => {
    const { pageReloader, replacedUrls } = createPageReloader('http://localhost:4200/');

    pageReloader.reloadWithoutLanguageParameter();

    expect(replacedUrls).toEqual(['http://localhost:4200/']);
  });

  test('throws when the document has no window', () => {
    TestBed.configureTestingModule({
      providers: [{ provide: DOCUMENT, useValue: { defaultView: null } }],
    });
    const pageReloader = TestBed.inject(PageReloader);

    expect(() => pageReloader.reloadWithoutLanguageParameter()).toThrow(
      'The page cannot be reloaded without a browser window',
    );
  });
});
