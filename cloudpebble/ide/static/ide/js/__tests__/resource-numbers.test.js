import { describe, it, expect } from 'vitest';
import { readFileSync } from 'fs';
import { resolve } from 'path';

// Loads resources.js with a minimal underscore; only what resource_numbers uses.
function loadResourceNumbers() {
    const _ = {
        values: o => Object.values(o),
        sortBy: (a, k) => [...a].sort((x, y) => x[k] - y[k]),
        throttle: f => f,
        each: (a, f) => a.forEach(f),
        debounce: f => f,
    };
    const CloudPebble = {};
    new Function('CloudPebble', '_', 'gettext', readFileSync(resolve(__dirname, '..', 'resources.js'), 'utf8'))(CloudPebble, _, s => s);
    return CloudPebble.Resources.ResourceNumbers;
}

describe('resource_numbers', () => {
    const numbers = loadResourceNumbers();

    it('numbers identifiers from 1 in resource creation order, not name order', () => {
        expect(numbers({
            'z.png': { id: 5, identifiers: ['ZED'], extra: {} },
            'a.png': { id: 9, identifiers: ['ALPHA', 'ALPHA_SMALL'], extra: {} },
            'trans.png': { id: 12, kind: 'png-trans', identifiers: ['T_WHITE', 'T_BLACK'], extra: { T: { target_platforms: null } } },
            'two.png': { id: 13, kind: 'png-trans', identifiers: ['U', 'V'], extra: {} },
            'last.png': { id: 14, identifiers: ['LAST'], extra: {} },
        })).toEqual({ ZED: 1, ALPHA: 2, ALPHA_SMALL: 3, T_WHITE: 4, T_BLACK: 5, U_WHITE: 6, U_BLACK: 7, V_WHITE: 8, V_BLACK: 9, LAST: 10 });
    });

    it('stops at a platform-restricted identifier, since later numbers differ per platform', () => {
        expect(numbers({
            'a.png': { id: 1, identifiers: ['A'], extra: { A: { target_platforms: null } } },
            'b.png': { id: 2, identifiers: ['B'], extra: { B: { target_platforms: ['emery'] } } },
            'c.png': { id: 3, identifiers: ['C'], extra: {} },
        })).toEqual({ A: 1 });
        expect(numbers({ 'a.png': { id: 1, identifiers: ['A'], extra: { A: { target_platforms: [] } } } })).toEqual({});
    });
});
