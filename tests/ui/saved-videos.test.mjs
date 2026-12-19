import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

function appFixture({confirm = true, ok = true} = {}) {
    const calls = [];
    const context = {
        window: {confirm: () => confirm, alert: text => calls.push(['alert', text])},
        fetch: async (...args) => {
            calls.push(['fetch', ...args]);
            return {ok, json: async () => ({detail: 'Video is in use'})};
        },
        document: {createElement: () => ({})},
    };
    vm.createContext(context);
    const source = readFileSync(new URL('../../web/js/main.js', import.meta.url), 'utf8')
        .replace('const app = new App();', 'const app = Object.create(App.prototype);');
    vm.runInContext(source, context);
    const app = context.window.app;
    app.currentProjectId = 'v2-project';
    const video = {
        src: 'before', pause: () => calls.push(['pause']),
        removeAttribute: name => calls.push(['removeAttribute', name]),
        load: () => calls.push(['load']),
    };
    const parent = {querySelector: () => null, replaceChildren: () => calls.push(['empty'])};
    const card = {querySelector: () => video, remove: () => calls.push(['remove']), parentElement: parent};
    const button = {
        dataset: {deleteOutput: encodeURIComponent("sample 'cut'.mp4"), project: 'v2-project'},
        closest: () => card, disabled: false,
    };
    return {app, button, calls, video};
}

test('canceling confirmation does not request deletion or unload the player', async () => {
    const {app, button, calls} = appFixture({confirm: false});
    await app.deleteSavedVideo(button);
    assert.equal(calls.length, 0);
    assert.equal(button.disabled, false);
});

test('permanent deletion unloads the player, encodes the name, and removes its card', async () => {
    const {app, button, calls} = appFixture();
    await app.deleteSavedVideo(button);
    assert.deepEqual(calls.slice(0, 3), [['pause'], ['removeAttribute', 'src'], ['load']]);
    const request = calls.find(item => item[0] === 'fetch');
    assert.equal(request[1], app.outputUrl("sample 'cut'.mp4") + '?confirm=true');
    assert.equal(request[2].method, 'DELETE');
    assert.ok(calls.some(item => item[0] === 'remove'));
});

test('failed deletion retains its card and restores the player', async () => {
    const {app, button, calls, video} = appFixture({ok: false});
    await app.deleteSavedVideo(button);
    assert.equal(button.disabled, false);
    assert.equal(video.src, app.outputUrl("sample 'cut'.mp4"));
    assert.ok(!calls.some(item => item[0] === 'remove'));
    assert.ok(calls.some(item => item[0] === 'alert'));
});

test('switching projects cannot redirect a saved cards deletion to another project', async () => {
    const {app, button, calls} = appFixture();
    app.currentProjectId = 'another-project';
    await app.deleteSavedVideo(button);
    const request = calls.find(item => item[0] === 'fetch');
    assert.ok(request[1].startsWith('/api/v1/projects/v2-project/outputs/'));
});
