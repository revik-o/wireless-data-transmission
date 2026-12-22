import { generateDesignTokens } from './generate-design-tokens.mjs';
import { generateIcons } from './icons/generate-icons.mjs';
import { repositoryRoot } from './output-targets.mjs';

await generateDesignTokens(repositoryRoot);
generateIcons(repositoryRoot);
