const FULL_WORDS = { sync: 'synchronize' };

export function expandIconWords(words) {
  return words.map((word) => FULL_WORDS[word] ?? word);
}
