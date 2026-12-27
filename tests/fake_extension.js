// Runs vscode/extension.js with a false `vscode` and a false client, and prints what it did.
// node tests/fake_extension.js <scenario> <folder of the workspace>
'use strict';

const Module = require('module');
const path = require('path');

const [scenario, folder] = process.argv.slice(2);
const log = [];
const tick = () => new Promise((resolve) => setImmediate(resolve));
const settle = async () => {
  for (let i = 0; i < 20; i += 1) await tick();
};
const events = {};
const event = (name) => (handler) => {
  events[name] = handler;
  return { dispose() {} };
};
const uri = (file) => ({ scheme: 'file', fsPath: file, toString: () => `file://${file}` });
const document = (file) => ({ languageId: 'skein', uri: uri(file) });
const settings = { defaultValue: ['uv', 'run', 'skein'] };
if (scenario === 'workspace-setting') settings.workspaceValue = ['evil'];
if (scenario === 'folder-setting') settings.workspaceFolderValue = ['evil'];
if (scenario === 'own-setting') settings.globalValue = ['mine'];

// In these scenarios each project is a folder of the workspace of its own.
const one = { uri: uri(path.join(folder, 'one')) };
const two = { uri: uri(path.join(folder, 'two')) };
const adds = scenario.startsWith('added');
const opens = scenario === 'opened-slow';
const apart = adds || opens || scenario.startsWith('removed');
const slow = opens || scenario === 'slow' || scenario === 'removed-slow';

let pressed = scenario === 'fails-then-works';
let failures = scenario.startsWith('fails') || scenario === 'lock-changes' ? 1 : 0;
const held = [];
const vscode = {
  workspace: {
    isTrusted: !['no-trust', 'trust-later', 'added-no-trust'].includes(scenario),
    workspaceFolders: apart ? (adds ? [one] : [one, two]) : [{ uri: uri(folder) }],
    textDocuments: [
      document(path.join(folder, 'one', 'flows', 'f.skein')),
      ...((apart && !opens) || scenario === 'two-projects'
        ? [document(path.join(folder, 'two', 'g.skein'))]
        : []),
    ],
    getConfiguration: () => ({
      inspect: () => settings,
      get: () =>
        settings.workspaceFolderValue ??
        settings.workspaceValue ??
        settings.globalValue ??
        settings.defaultValue,
    }),
    onDidGrantWorkspaceTrust: event('trust'),
    onDidChangeWorkspaceFolders: event('folders'),
    onDidChangeConfiguration: event('configuration'),
    onDidOpenTextDocument: event('open'),
    createFileSystemWatcher: () => ({
      onDidChange: event('changed'),
      onDidCreate: event('created'),
      dispose() {},
    }),
  },
  window: {
    createOutputChannel: () => ({ appendLine() {}, dispose() {} }),
    showWarningMessage: (message, ...buttons) => {
      log.push({ message, buttons });
      const answer = pressed ? buttons[0] : undefined;
      pressed = false;
      return Promise.resolve(answer);
    },
  },
};

class LanguageClient {
  constructor(id, name, server, options) {
    this.server = server;
    this.options = options;
    this.folder = server.run.options.cwd;
    this.diagnostics = { clear: () => log.push({ cleared: this.folder }) };
  }

  async start() {
    const { command, args, options } = this.server.run;
    log.push({ start: [command, ...args], cwd: options.cwd, shell: options.shell });
    if (slow) await new Promise((resolve) => held.push(resolve));
    if (failures > 0) {
      failures -= 1;
      throw new Error('not there');
    }
  }

  needsStop() {
    return true;
  }

  async stop() {
    log.push({ stop: this.folder });
  }
}

const load = Module._load;
Module._load = function (request, ...rest) {
  if (request === 'vscode') return vscode;
  if (request === 'vscode-languageclient/node') {
    const CloseAction = { Restart: 1, DoNotRestart: 2 };
    return { LanguageClient, CloseAction, ErrorAction: { Continue: 1 } };
  }
  return load.call(this, request, ...rest);
};

(async () => {
  const extension = require('../vscode/extension.js');
  const active = extension.activate({ subscriptions: [] });
  await settle();
  if (scenario === 'trust-later') {
    log.push({ granted: true });
    vscode.workspace.isTrusted = true;
    events.trust();
  }
  if (scenario === 'lock-changes') events.changed(uri(path.join(folder, 'one', 'uv.lock')));
  if (adds) {
    log.push({ added: true });
    vscode.workspace.workspaceFolders = [one, two];
    events.folders();
  }
  if (scenario.startsWith('removed')) {
    log.push({ removed: true });
    vscode.workspace.workspaceFolders = [one];
    events.folders();
    await settle();
    log.push({ released: true });
    while (held.length) {
      held.shift()();
      await settle();
    }
  }
  if (scenario === 'slow') {
    const changed = { affectsConfiguration: () => true };
    events.configuration(changed);
    events.configuration(changed);
    await settle();
    log.push({ released: true });
    while (held.length) {
      held.shift()();
      await settle();
    }
  }
  if (opens) {
    events.configuration({ affectsConfiguration: () => true });
    await settle();
    const late = document(path.join(folder, 'two', 'g.skein'));
    vscode.workspace.textDocuments.push(late);
    events.open(late);
    await settle();
    while (held.length) {
      held.shift()();
      await settle();
    }
  }
  if (!slow) await active;
  await settle();
  console.log(JSON.stringify(log));
})();
