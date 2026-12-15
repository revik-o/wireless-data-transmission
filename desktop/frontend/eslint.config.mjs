import eslintJavascript from '@eslint/js';
import angular from 'angular-eslint';
import { defineConfig } from 'eslint/config';
import typescriptEslint from 'typescript-eslint';

export default defineConfig(
  {
    ignores: [
      'dist/**',
      '.angular/**',
      'node_modules/**',
      'test-results/**',
      'playwright-report/**',
      'src/app/bridge/generated/**',
    ],
  },
  {
    files: ['**/*.ts'],
    extends: [
      eslintJavascript.configs.recommended,
      typescriptEslint.configs.strict,
      typescriptEslint.configs.stylistic,
      angular.configs.tsRecommended,
    ],
    processor: angular.processInlineTemplates,
    rules: {
      '@angular-eslint/directive-selector': [
        'error',
        { type: 'attribute', prefix: 'wdt', style: 'camelCase' },
      ],
      '@angular-eslint/component-selector': [
        'error',
        { type: 'element', prefix: 'wdt', style: 'kebab-case' },
      ],
      '@typescript-eslint/no-explicit-any': 'error',
      '@typescript-eslint/no-extraneous-class': ['error', { allowWithDecorator: true }],
      '@typescript-eslint/explicit-member-accessibility': ['error', { accessibility: 'no-public' }],
    },
  },
  {
    files: ['src/app/**/*.html'],
    extends: [angular.configs.templateRecommended, angular.configs.templateAccessibility],
    rules: {
      '@angular-eslint/template/i18n': [
        'error',
        {
          checkId: true,
          checkText: true,
          checkAttributes: true,
          requireDescription: false,
          ignoreAttributes: ['data-testid', 'data-tauri-drag-region', 'aria-labelledby'],
        },
      ],
    },
  },
);
