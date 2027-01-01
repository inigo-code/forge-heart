import assert from 'node:assert/strict';
import { test } from 'node:test';

import { pictureHeight } from '../src/lib/room.ts';

const text = (lines: number, line = 24) => ({ top: 16, height: lines * line, line, rest: 8 + (18 * line) / 24 });
const shown = (ideal: number, room: number, t: ReturnType<typeof text>) => (room - pictureHeight(ideal, room, t) - t.top) / t.line;

test('the prompt under a picture shows in whole lines, and the picture never shrinks', () => {
  for (const line of [24, 31.2]) for (const lines of [1, 2, 3, 9]) for (let under = 1; under < 400; under++) {
    const t = text(lines, line), tall = pictureHeight(490, 490 + under, t), n = shown(490, 490 + under, t);
    assert.ok(tall >= 490 && tall <= 490 + under, `${tall}`);
    if (tall === 490 && t.top + t.height + t.rest <= under) continue; // all of it fits
    assert.ok(tall === 490 + under || Math.abs(n - Math.round(n)) < 1e-6, `${lines} lines, ${under}: ${n}`);
    assert.ok(tall - 490 <= t.top + line + 0.001 || n === lines, `${tall}`);
  }
});

test('nothing changes before the page has been measured, or when the prompt is below it', () => {
  assert.equal(pictureHeight(490, 0, text(2)), 490);
  assert.equal(pictureHeight(490, 545, text(0)), 490);
  assert.equal(pictureHeight(490, 450, text(2)), 490);
});
