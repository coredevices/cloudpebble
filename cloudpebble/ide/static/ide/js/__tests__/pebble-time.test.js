import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { runInNewContext } from 'node:vm';
import { expect, it, vi } from 'vitest';

const source = readFileSync(resolve(__dirname, '../pebble.js'), 'utf8');
const now = Date.UTC(2026, 0, 1, 0, 15);

async function connect(kind, offset) {
    class BrowserDate extends Date {
        constructor() { super(now); }
        static now() { return now; }
        getTimezoneOffset() { return offset; }
    }

    const element = {
        find: () => element, attr: () => element, addClass() {}, removeClass() {}
    };
    const context = {
        Date: BrowserDate,
        Promise: class extends Promise {
            static join(...values) { return Promise.all(values); }
        },
        window: {}, localStorage: {}, USER_SETTINGS: {}, CLOUDPEBBLE_PROXY: '',
        _: { extend: Object.assign }, Backbone: { Events: {} }, gettext: s => s,
        $: () => element, setInterval() {}, clearInterval() {},
        URL_BOOT_IMG: { aplite: { size: [144, 168] }, basalt: { size: [144, 168] } },
        QEmu: class {
            on() {}
            async connect() {}
            getWebsocketURL() {}
            getToken() {}
        },
        Pebble: class {
            set_time = vi.fn();
            set_time_utc = vi.fn();
            on(event, callback) {
                if (event === 'open') callback();
            }
            off() {}
            enable_app_logs() {}
        }
    };
    runInNewContext(source, context);
    return context.SharedPebble.getPebble(context.ConnectionType[kind], { showProgress: false });
}

it.each([
    ['QemuAplite', -330],
    ['QemuAplite', 480],
    ['QemuBasalt', 480],
])('syncs %s to UTC with browser offset %i minutes', async (kind, offset) => {
    const watch = await connect(kind, offset);
    expect(watch.set_time_utc.mock.calls).toEqual([[now]]);
    expect(watch.set_time).not.toHaveBeenCalled();
});

it('leaves the phone-connected watch clock alone', async () => {
    const watch = await connect('Phone', 480);
    expect(watch.set_time_utc).not.toHaveBeenCalled();
    expect(watch.set_time).not.toHaveBeenCalled();
});
