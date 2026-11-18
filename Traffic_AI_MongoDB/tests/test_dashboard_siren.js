const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const dashboardPath = path.join(__dirname, '..', 'static', 'js', 'dashboard.js');
const dashboardSource = fs.readFileSync(dashboardPath, 'utf8');

class FakeAudioContext {
    constructor() {
        this.state = 'suspended';
        this.currentTime = 0;
        this.destination = {};
        this.oscillators = [];
        FakeAudioContext.instances.push(this);
    }

    async resume() {
        this.state = 'running';
    }

    createOscillator() {
        const oscillator = {
            frequency: { setValueAtTime() {}, exponentialRampToValueAtTime() {} },
            connect() {},
            start: () => { this.oscillators.push(oscillator); },
            stop() {}
        };
        return oscillator;
    }

    createGain() {
        return {
            gain: { setValueAtTime() {}, exponentialRampToValueAtTime() {} },
            connect() {}
        };
    }
}
FakeAudioContext.instances = [];

function createHarness(
    fetchImpl = async () => ({ ok: true, json: async () => ({ alerts: [] }) }),
    AudioContextClass = FakeAudioContext
) {
    FakeAudioContext.instances = [];
    const elements = new Map();
    const intervals = new Map();
    let nextIntervalId = 1;
    const ids = [
        'btn-enable-siren', 'btn-mute-siren', 'operator-notification-ack',
        'siren-state', 'operator-notification', 'operator-notification-title',
        'operator-notification-detail', 'operator-notification-action'
    ];
    ids.forEach(id => elements.set(id, {
        textContent: '',
        style: {},
        disabled: false,
        handlers: {},
        addEventListener(name, handler) { this.handlers[name] = handler; }
    }));

    const sandbox = {
        document: {
            addEventListener() {},
            getElementById(id) { return elements.get(id) || null; }
        },
        window: {
            AudioContext: AudioContextClass,
            setInterval(callback, delay) {
                const id = nextIntervalId++;
                intervals.set(id, { callback, delay });
                return id;
            },
            clearInterval(id) { intervals.delete(id); }
        },
        AudioContext: AudioContextClass,
        fetch: fetchImpl,
        console: { error() {}, warn() {} },
        alert() {}
    };
    vm.createContext(sandbox);
    vm.runInContext(dashboardSource, sandbox, { filename: dashboardPath });
    return { sandbox, elements, intervals };
}

function enableAudio(harness) {
    vm.runInContext(
        'alarmAudioContext = new AudioContext(); alarmAudioContext.state = "running"; alarmSoundEnabled = true;',
        harness.sandbox
    );
    return FakeAudioContext.instances[0];
}

test('enable button resumes audio and schedules a test tone', async () => {
    const harness = createHarness();
    harness.sandbox.initTrafficAlarmControls();

    await harness.elements.get('btn-enable-siren').handlers.click();

    assert.equal(FakeAudioContext.instances[0].state, 'running');
    assert.equal(FakeAudioContext.instances[0].oscillators.length, 1);
    assert.match(harness.elements.get('siren-state').textContent, /Audio enabled/);
});

test('enable button reports blocked browser audio', async () => {
    class BlockedAudioContext extends FakeAudioContext {
        async resume() { throw new Error('Permission denied'); }
    }
    const harness = createHarness(undefined, BlockedAudioContext);
    harness.sandbox.initTrafficAlarmControls();

    await harness.elements.get('btn-enable-siren').handlers.click();

    assert.match(harness.elements.get('siren-state').textContent, /Audio blocked: Permission denied/);
    assert.match(harness.elements.get('btn-enable-siren').textContent, /Enable & test/);
});

test('each new HIGH alert sounds once, without repeating on later polls', () => {
    const harness = createHarness();
    const audio = enableAudio(harness);
    const high = { id: 1, status: 'New', risk_level: 'HIGH', risk_score: 78 };

    harness.sandbox.updateOperatorAlarm([high]);
    harness.sandbox.updateOperatorAlarm([high]);
    harness.sandbox.updateOperatorAlarm([{ ...high, id: 2 }]);

    assert.equal(audio.oscillators.length, 2);
});

test('CRITICAL alerts repeat and stop when acknowledged', () => {
    const harness = createHarness();
    const audio = enableAudio(harness);
    const critical = { id: 7, status: 'New', risk_level: 'CRITICAL', risk_score: 91 };

    harness.sandbox.updateOperatorAlarm([critical]);
    assert.equal(audio.oscillators.length, 1);
    assert.equal(harness.intervals.size, 1);
    [...harness.intervals.values()][0].callback();
    assert.equal(audio.oscillators.length, 2);

    harness.sandbox.updateOperatorAlarm([{ ...critical, status: 'Acknowledged' }]);
    assert.equal(harness.intervals.size, 0);
});

test('HIGH-to-CRITICAL escalation starts the repeating siren for the same alert', () => {
    const harness = createHarness();
    const audio = enableAudio(harness);
    const alert = { id: 8, status: 'New', risk_level: 'HIGH', risk_score: 74 };

    harness.sandbox.updateOperatorAlarm([alert]);
    harness.sandbox.updateOperatorAlarm([{ ...alert, risk_level: 'CRITICAL', risk_score: 90 }]);

    assert.equal(audio.oscillators.length, 2);
    assert.equal(harness.intervals.size, 1);
});

test('mute stops the repeating alarm and unmute permits it again', async () => {
    const harness = createHarness();
    const audio = enableAudio(harness);
    harness.sandbox.initTrafficAlarmControls();
    const critical = { id: 9, status: 'New', risk_level: 'CRITICAL', risk_score: 95 };
    harness.sandbox.updateOperatorAlarm([critical]);

    await harness.elements.get('btn-mute-siren').handlers.click();
    assert.equal(harness.intervals.size, 0);
    assert.match(harness.elements.get('btn-mute-siren').textContent, /Unmute/);

    harness.sandbox.updateOperatorAlarm([critical]);
    assert.equal(audio.oscillators.length, 1);

    await harness.elements.get('btn-mute-siren').handlers.click();
    harness.sandbox.updateOperatorAlarm([critical]);
    assert.equal(harness.intervals.size, 1);
});

test('successful acknowledgement or resolution stops the matching critical alarm', async () => {
    for (const action of ['acknowledgeTrafficAlert', 'resolveTrafficAlert']) {
        const harness = createHarness(async url => ({
            ok: true,
            json: async () => url.includes('/acknowledge') || url.includes('/resolve')
                ? { success: true }
                : { alerts: [] }
        }));
        enableAudio(harness);
        harness.sandbox.updateOperatorAlarm([
            { id: 12, status: 'New', risk_level: 'CRITICAL', risk_score: 94 }
        ]);
        assert.equal(harness.intervals.size, 1);

        await harness.sandbox[action](12);

        assert.equal(harness.intervals.size, 0, `${action} must stop the matching alarm`);
    }
});

test('alert polling skips a duplicate request while the first is pending', async () => {
    let requestCount = 0;
    let finishRequest;
    const harness = createHarness(() => {
        requestCount += 1;
        return new Promise(resolve => { finishRequest = resolve; });
    });

    const first = harness.sandbox.loadAlertsList();
    await harness.sandbox.loadAlertsList();
    assert.equal(requestCount, 1);

    finishRequest({ ok: true, json: async () => ({ alerts: [] }) });
    await first;
});

test('alert API errors are visible in the dashboard', async () => {
    const harness = createHarness(async () => ({
        ok: false,
        status: 503,
        json: async () => ({ error: 'MongoDB is unavailable.' })
    }));
    const alertContainer = { textContent: '' };
    harness.elements.set('alerts-container', alertContainer);

    await harness.sandbox.loadAlertsList();

    assert.equal(alertContainer.textContent, 'Unable to load alert history: MongoDB is unavailable.');
});
