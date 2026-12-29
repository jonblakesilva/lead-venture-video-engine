import assert from 'node:assert/strict';
import test from 'node:test';
import {musicLevel, speechSpans} from '../src/ducking.ts';

const spans = speechSpans([{text: 'a', start: 2, end: 2.4}, {text: 'b', start: 2.6, end: 3}, {text: 'c', start: 6, end: 7}]);
const at = (t) => musicLevel(t, 10, 0.2, spans);
test('short gaps are bridged', () => assert.deepEqual(spans, [{start: 2, end: 3}, {start: 6, end: 7}]));
test('music drops under speech, returns between, fades at the end', () => {
  assert.equal(at(1), 0.2);
  assert.ok(Math.abs(at(2.5) - 0.07) < 1e-9);
  assert.ok(at(1.9) < 0.2 && at(1.9) > 0.07);
  assert.equal(at(5), 0.2);
  assert.equal(at(10), 0);
});
test('duck of 1 turns ducking off', () => assert.equal(musicLevel(2.5, 10, 0.2, spans, 1), 0.2));
