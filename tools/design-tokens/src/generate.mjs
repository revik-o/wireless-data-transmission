import { generateDesignTokens } from './generate-design-tokens.mjs';
import { repositoryRoot } from './output-targets.mjs';

await generateDesignTokens(repositoryRoot);
