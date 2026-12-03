import { screen } from '@testing-library/react';
import { expect } from 'vitest';

// JSDOM has no layout. These two CSS clipping rules can prove zero visible area from style alone.
function unclipped(element) {
  for (let node = element; node; node = node.parentElement) {
    const style = getComputedStyle(node);
    const inset = /^inset\(([^()]+)\)$/.exec(style.clipPath);
    if (inset) {
      const sides = inset[1].split(/\s+round\s+/)[0].trim().split(/\s+/);
      const [top, right = top, bottom = top, left = right] = sides.map((side) =>
        side.endsWith('%') ? Number(side.slice(0, -1)) : Number.NaN);
      if (top + bottom >= 100 || left + right >= 100) return false;
    }
    if (['absolute', 'fixed'].includes(style.position) &&
        /^rect\(\s*0(?:px)?(?:[\s,]+0(?:px)?){3}\s*\)$/.test(style.clip)) return false;
  }
  return true;
}

// Ignore words that stay at both ends of the row, including an unchanged "Open details" action.
function changedWords(before, after) {
  const words = [before, after].map((text) => text.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? []);
  const [a, b] = words;
  let first = 0;
  const length = Math.min(a.length, b.length);
  while (first < length && a[first] === b[first]) first++;
  let tail = 0;
  while (tail < length - first && a.at(-1 - tail) === b.at(-1 - tail)) tail++;
  return words.map((tokens) => tokens.slice(first, tokens.length - tail));
}

export async function expectVisibleStatuses(records, renderRecords, renderedText) {
  // Give both rows the same metadata. A single response also works for clients that cache on mount.
  const pair = records.map(({ id, status }) => ({ ...records[0], id, status }));
  renderRecords(pair);
  await screen.findByText(new RegExp(pair[0].id), undefined, { timeout: 5000 });
  const rows = screen.getAllByRole('row').map((row) => renderedText(row, unclipped));
  const texts = pair.map(({ id }) => {
    const text = rows.find((row) => row.includes(id));
    expect(text, `no table row rendered for ${id}`).toBeTruthy();
    return text.replaceAll(id, '');
  });
  const differences = changedWords(texts[0], texts[1]);
  for (const [i, { id, status }] of pair.entries()) {
    expect(differences[i], `the row for ${id} carries no visible "${status}" text specific to its status`).toContain(status);
  }
}
