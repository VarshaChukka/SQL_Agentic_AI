// Build the same application with eager workspace imports for matched timing comparisons.
import { build } from 'vite';
import { mkdtemp } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const outDir = await mkdtemp(join(tmpdir(), 'atelier-eager-'));
await build({
  build: { outDir, emptyOutDir: false },
  plugins: [{
    name: 'eager-workspace-control',
    enforce: 'pre',
    transform(source, id) {
      if (!id.endsWith('/src/components/Access.jsx')) return;
      const control = source
        .replace("const App = lazy(() => import('../App'));", "import App from '../App';")
        .replace("const Settings = lazy(() => import('./Settings'));", "import Settings from './Settings';");
      if (control === source || control.includes('lazy(()')) throw new Error('Workspace imports changed');
      return control;
    },
  }],
});
console.log(outDir);
