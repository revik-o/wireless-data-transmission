import { expect, test } from '@playwright/test';

interface LanguageExpectation {
  readonly language: string;
  readonly applicationName: string;
  readonly fakeTransferHeading: string;
  readonly completedState: string;
  readonly itemCount: string;
}

const languageExpectations: readonly LanguageExpectation[] = [
  {
    language: 'en',
    applicationName: 'Wireless Data Transmission',
    fakeTransferHeading: 'Fake transfer',
    completedState: 'Completed',
    itemCount: '3 files',
  },
  {
    language: 'ru',
    applicationName: 'Wireless Data Transmission',
    fakeTransferHeading: 'Тестовая передача',
    completedState: 'Завершено',
    itemCount: '3 файла',
  },
  {
    language: 'uk',
    applicationName: 'Wireless Data Transmission',
    fakeTransferHeading: 'Тестова передача',
    completedState: 'Завершено',
    itemCount: '3 файли',
  },
];

for (const expectation of languageExpectations) {
  test(`placeholder screen shows the translated name and a fake transfer in ${expectation.language}`, async ({
    page,
  }) => {
    await page.goto(`/?language=${expectation.language}`);

    await expect(page.getByRole('heading', { level: 1 })).toHaveText(expectation.applicationName);
    await expect(page.getByRole('heading', { level: 2 })).toHaveText(
      expectation.fakeTransferHeading,
    );
    await expect(page.locator('html')).toHaveAttribute('lang', expectation.language);

    await page.getByRole('main').getByRole('button').click();

    await expect(page.getByTestId('transfer-state')).toHaveText(expectation.completedState);
    await expect(page.getByTestId('transfer-item-count')).toHaveText(expectation.itemCount);
  });
}

test('choosing a language in the picker reloads the application in that language', async ({
  page,
}) => {
  await page.goto('/?language=en');

  await page.getByRole('combobox', { name: 'Language' }).selectOption('uk');

  await expect(page.getByRole('heading', { level: 2 })).toHaveText('Тестова передача');
});

test('the window buttons, the language picker and the fake transfer button work with the keyboard only', async ({
  page,
}) => {
  await page.goto('/?language=ru');
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();

  for (const windowButtonName of ['Свернуть', 'Развернуть', 'Закрыть окно']) {
    await page.keyboard.press('Tab');
    await expect(page.getByRole('button', { name: windowButtonName })).toBeFocused();
  }

  await page.keyboard.press('Tab');
  await expect(page.getByRole('combobox', { name: 'Язык' })).toBeFocused();

  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Запустить тестовую передачу' })).toBeFocused();

  await page.keyboard.press('Enter');
  await expect(page.getByTestId('transfer-state')).toHaveText('Завершено');
});
