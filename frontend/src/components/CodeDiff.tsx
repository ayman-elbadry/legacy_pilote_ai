import { DiffEditor, loader } from '@monaco-editor/react';
import * as monaco from 'monaco-editor/editor/editor.api.js';
import 'monaco-editor/languages/definitions/python/register.js';
import EditorWorker from 'monaco-editor/editor/editor.worker.js?worker';

(self as unknown as {MonacoEnvironment: unknown}).MonacoEnvironment = { getWorker: () => new EditorWorker() };
loader.config({ monaco });

export default function CodeDiff({ original, modified }: {original: string; modified: string}) {
  return <DiffEditor height="540px" language="python" original={original} modified={modified} theme={document.documentElement.dataset.theme === 'light' ? 'vs' : 'vs-dark'} options={{ readOnly: true, minimap: { enabled: false }, renderSideBySide: window.innerWidth > 800, fontSize: 14, automaticLayout: true, scrollBeyondLastLine: false }} />;
}
