import { readFile } from 'node:fs/promises';

const [committedCatalogPath, extractedCatalogPath] = process.argv.slice(2);

async function readTranslations(catalogPath) {
  const catalog = JSON.parse(await readFile(catalogPath, 'utf8'));
  return catalog.translations;
}

const committedTranslations = await readTranslations(committedCatalogPath);
const extractedTranslations = await readTranslations(extractedCatalogPath);
const messageIdentifiers = new Set([
  ...Object.keys(committedTranslations),
  ...Object.keys(extractedTranslations),
]);

const differences = [];
for (const messageIdentifier of messageIdentifiers) {
  const committedMessage = committedTranslations[messageIdentifier];
  const extractedMessage = extractedTranslations[messageIdentifier];
  if (committedMessage === undefined) {
    differences.push(`not in ${committedCatalogPath}: ${messageIdentifier}`);
  } else if (extractedMessage === undefined) {
    differences.push(`not in the templates: ${messageIdentifier}`);
  } else if (committedMessage !== extractedMessage) {
    differences.push(`text differs: ${messageIdentifier}`);
  }
}

if (differences.length > 0) {
  console.error(
    `${committedCatalogPath} is out of date. Run npm run extract-i18n.\n${differences.join('\n')}`,
  );
  process.exit(1);
}
