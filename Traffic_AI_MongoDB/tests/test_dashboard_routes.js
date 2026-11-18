const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const dashboardPath = path.join(__dirname, '..', 'static', 'js', 'dashboard.js');
const dashboardSource = fs.readFileSync(dashboardPath, 'utf8');

class FakeElement {
    constructor() {
        this.textContent = '';
        this.style = {};
        this.handlers = {};
        this.children = [];
        this.classList = { contains: () => true };
    }

    addEventListener(name, handler) {
        this.handlers[name] = handler;
    }

    removeEventListener(name, handler) {
        if (this.handlers[name] === handler) delete this.handlers[name];
    }

    replaceChildren(...children) {
        this.children = children;
    }

    appendChild(child) {
        this.children.push(child);
    }
}

function createHarness() {
    const ids = [
        'route-candidate-picker',
        'route-candidate-heading',
        'route-candidate-options',
        'route-candidate-cancel',
        'route-prediction-status',
        'pane-routing'
    ];
    const elements = new Map(ids.map(id => [id, new FakeElement()]));
    const sandbox = {
        document: {
            addEventListener() {},
            getElementById(id) {
                return elements.get(id) || null;
            },
            createElement() {
                return new FakeElement();
            }
        },
        window: {},
        console: { error() {}, warn() {} },
        fetch: async () => ({ ok: true, json: async () => ({}) })
    };
    vm.createContext(sandbox);
    vm.runInContext(dashboardSource, sandbox, { filename: dashboardPath });
    return { sandbox, elements };
}

test('ambiguous route locations are presented as selectable in-page choices', async () => {
    const harness = createHarness();
    const candidates = [
        { display_name: 'Ameerpet, Hyderabad', lat: 17.43, lng: 78.44 },
        { display_name: 'Ameerpet Metro, Hyderabad', lat: 17.435, lng: 78.445 }
    ];

    const selection = harness.sandbox.chooseRouteCandidate(candidates, 'starting location');
    const panel = harness.elements.get('route-candidate-picker');
    const heading = harness.elements.get('route-candidate-heading');
    const options = harness.elements.get('route-candidate-options');

    assert.equal(panel.style.display, 'block');
    assert.equal(heading.textContent, 'Choose the correct starting location:');
    assert.equal(options.children.length, 2);
    assert.equal(options.children[1].textContent, '2. Ameerpet Metro, Hyderabad');

    options.children[1].handlers.click();

    assert.equal(await selection, candidates[1]);
    assert.equal(panel.style.display, 'none');
    assert.equal(options.children.length, 0);
});

test('route location selection can be cancelled', async () => {
    const harness = createHarness();
    const selection = harness.sandbox.chooseRouteCandidate(
        [{ display_name: 'Ameerpet, Hyderabad', lat: 17.43, lng: 78.44 }],
        'starting location'
    );

    harness.elements.get('route-candidate-cancel').handlers.click();

    assert.equal(await selection, null);
});
