// The extension starts `skein lsp` in the folder of each project and leaves the rest to it.
// Colours and keywords need none of this: they work without the server.
'use strict';

const fs = require('fs');
const path = require('path');
const vscode = require('vscode');
const { LanguageClient, CloseAction, ErrorAction } = require('vscode-languageclient/node');

const HELP =
  'Skein: completion and problems are off, because `skein lsp` did not start. ' +
  'Run `uv run skein add editor` in the project. Without skein-tools: ' +
  '`pip install skein-editor`. ' +
  'Or set `skein.command`. Colours still work.';
const AGAIN = 'Try again';

const clients = new Map(); // the folder of a project to its client and its start
let output;
let restarting;

// The command is read from the settings of the person only: a project from others must not
// choose the program that runs.
function command() {
  const found = vscode.workspace.getConfiguration('skein').inspect('command');
  const words = found.globalValue ?? found.defaultValue;
  const usable = Array.isArray(words) && words.length > 0;
  return usable && words.every((word) => typeof word === 'string') ? words : found.defaultValue;
}

function workspaceFolders() {
  return (vscode.workspace.workspaceFolders ?? [])
    .filter((folder) => folder.uri.scheme === 'file')
    .map((folder) => folder.uri.fsPath);
}

function within(folder, file) {
  const way = path.relative(folder, file);
  return way !== '..' && !way.startsWith(`..${path.sep}`) && !path.isAbsolute(way);
}

// The folder of the project of a flow: the nearest one above it with a skein.toml, but never
// above the folder of the workspace; else that folder.
function projectFolder(document) {
  if (document.languageId !== 'skein' || document.uri.scheme !== 'file') return undefined;
  const file = document.uri.fsPath;
  const top = workspaceFolders()
    .filter((folder) => within(folder, file))
    .sort((a, b) => b.length - a.length)[0];
  if (!top) return undefined;
  for (let folder = path.dirname(file); ; folder = path.dirname(folder)) {
    if (fs.existsSync(path.join(folder, 'skein.toml'))) return folder;
    if (path.relative(top, folder) === '' || folder === path.dirname(folder)) return top;
  }
}

// A client speaks of the flows of its own project only.
function middleware(folder) {
  const mine = (document) => projectFolder(document) === folder;
  const note = (document, next, value) => (mine(document) ? next(value) : Promise.resolve());
  return {
    didOpen: (document, next) => note(document, next, document),
    didChange: (event, next) => note(event.document, next, event),
    didSave: (document, next) => note(document, next, document),
    didClose: (document, next) => note(document, next, document),
    provideCompletionItem: (document, position, context, token, next) =>
      mine(document) ? next(document, position, context, token) : null,
    provideHover: (document, position, token, next) =>
      mine(document) ? next(document, position, token) : null,
    provideDefinition: (document, position, token, next) =>
      mine(document) ? next(document, position, token) : null,
  };
}

function create(folder, state) {
  const [program, ...first] = command();
  const run = {
    command: program,
    args: [...first, 'lsp'],
    options: { cwd: folder, shell: false },
  };
  const ended = [];
  return new LanguageClient(
    'skein',
    'Skein',
    { run, debug: run },
    {
      documentSelector: [{ scheme: 'file', language: 'skein' }],
      middleware: middleware(folder),
      outputChannel: output,
      initializationFailedHandler: () => false,
      errorHandler: {
        error: () => ({ action: ErrorAction.Continue, handled: true }),
        closed: () => {
          const now = Date.now();
          ended.push(now);
          while (now - ended[0] > 180000) ended.shift();
          if (state.started && ended.length <= 3) {
            return { action: CloseAction.Restart, handled: true };
          }
          if (state.started) failed(folder, state);
          return { action: CloseAction.DoNotRestart, handled: true };
        },
      },
    },
  );
}

function failed(folder, state) {
  if (clients.get(folder) !== state) return;
  clients.delete(folder);
  vscode.window.showWarningMessage(HELP, AGAIN).then((answer) => {
    if (answer === AGAIN) start(folder);
  });
}

function start(folder) {
  if (!folder || clients.has(folder) || !vscode.workspace.isTrusted) return undefined;
  const state = { started: false };
  clients.set(folder, state);
  state.starting = (async () => {
    try {
      state.client = create(folder, state);
      await state.client.start();
      state.started = true;
    } catch (error) {
      output.appendLine(String(error));
      failed(folder, state);
    }
  })();
  return state.starting;
}

function startAll() {
  return Promise.all([...new Set(vscode.workspace.textDocuments.map(projectFolder))].map(start));
}

async function stop() {
  const old = [...clients.values()];
  // At once: a client that starts while these end is a new one and stays.
  clients.clear();
  await Promise.all(old.map((state) => state.starting));
  await Promise.all(
    old.map(async ({ client }) => {
      if (client && client.needsStop()) await client.stop();
    }),
  );
}

// Stops the server of a folder that left the workspace. Its problems go with it: no close
// of a file is passed to it any more.
async function drop(folder) {
  const state = clients.get(folder);
  clients.delete(folder);
  await state.starting;
  const { client } = state;
  if (!client) return;
  client.diagnostics?.clear();
  if (client.needsStop()) await client.stop();
}

async function foldersChanged() {
  const open = workspaceFolders();
  const gone = [...clients.keys()].filter((folder) => !open.some((top) => within(top, folder)));
  await Promise.all(
    gone.map((folder) => drop(folder).catch((error) => output.appendLine(String(error)))),
  );
  await startAll();
}

// Changes that come while a restart waits are part of it.
function restart() {
  restarting ??= stop()
    .catch((error) => output.appendLine(String(error)))
    .then(() => {
      restarting = undefined;
      return startAll();
    });
  return restarting;
}

function activate(context) {
  output = vscode.window.createOutputChannel('Skein');
  // A change of these files may have brought the server: projects without one are tried again.
  const watcher = vscode.workspace.createFileSystemWatcher('**/{uv.lock,pyproject.toml}');
  watcher.onDidChange(startAll);
  watcher.onDidCreate(startAll);
  context.subscriptions.push(
    output,
    watcher,
    vscode.workspace.onDidOpenTextDocument((document) => start(projectFolder(document))),
    vscode.workspace.onDidGrantWorkspaceTrust(startAll),
    vscode.workspace.onDidChangeWorkspaceFolders(foldersChanged),
    vscode.workspace.onDidChangeConfiguration((event) => {
      if (event.affectsConfiguration('skein.command')) restart();
    }),
  );
  return startAll();
}

module.exports = { activate, deactivate: stop };
