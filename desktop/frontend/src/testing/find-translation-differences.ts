import { TranslationCatalog } from './translation-catalog';

const placeholderPattern = /\{\$?([A-Z][A-Z0-9_]*)\}|\b(VAR_[A-Z]+)\b/g;

function placeholderNames(message: string): readonly string[] {
  const names = Array.from(
    message.matchAll(placeholderPattern),
    (match) => match[1] ?? match[2] ?? '',
  );
  return Array.from(new Set(names)).sort();
}

export function findTranslationDifferences(
  sourceCatalog: TranslationCatalog,
  translatedCatalog: TranslationCatalog,
): readonly string[] {
  const differences: string[] = [];
  const locale = translatedCatalog.locale;
  for (const [messageIdentifier, sourceMessage] of Object.entries(sourceCatalog.translations)) {
    const translatedMessage = translatedCatalog.translations[messageIdentifier];
    if (translatedMessage === undefined) {
      differences.push(`${locale}: missing message identifier ${messageIdentifier}`);
    } else if (
      placeholderNames(sourceMessage).join(',') !== placeholderNames(translatedMessage).join(',')
    ) {
      differences.push(`${locale}: placeholders differ for ${messageIdentifier}`);
    }
  }
  for (const messageIdentifier of Object.keys(translatedCatalog.translations)) {
    if (sourceCatalog.translations[messageIdentifier] === undefined) {
      differences.push(`${locale}: unexpected message identifier ${messageIdentifier}`);
    }
  }
  return differences;
}
