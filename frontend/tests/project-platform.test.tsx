// Unit UI contracts only. No provider/migration results are fabricated here.
import {fireEvent,render,screen,waitFor} from '@testing-library/react';
import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest';
import {MemoryRouter} from 'react-router-dom';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import FileTree from '../src/components/FileTree';
import NewMigration from '../src/components/NewMigration';
import MigrationMode from '../src/components/MigrationMode';
import type {Migration} from '../src/types';

beforeEach(()=>sessionStorage.clear());
afterEach(()=>sessionStorage.clear());

describe('Complete project import UI',()=>{
  it('shows static limits and test classification without posting an execution or approval',async()=>{
    const fetch=vi.fn(async()=>({ok:true,json:async()=>({unittest_methods:2,methods:[{category:'business_candidate_requires_review'},{category:'integration_requires_isolation'}],files:[{file:'tests/driver.py',unittest_methods:2,requires_isolation:true,requires_interactive_session:true,findings:[{line:3,operation:'subprocess.Popen'}]}]})}));
    vi.stubGlobal('fetch',fetch);
    const cache=new QueryClient({defaultOptions:{queries:{retry:false}}});
    render(<QueryClientProvider client={cache}><MemoryRouter><MigrationMode migration={{id:'static-unit',state:{validation_mode:'static'}} as Migration}/></MemoryRouter></QueryClientProvider>);
    expect(screen.getByText('MODE STATIQUE — AUCUNE EXÉCUTION DU PROJET')).toBeVisible();
    expect(await screen.findByText(/2 méthodes unittest détectées/)).toBeVisible();
    expect(screen.getByText(/session Windows interactive requise/)).toBeVisible();
    expect(fetch.mock.calls).toHaveLength(1);
    expect(screen.queryByRole('button',{name:/Approuver/})).not.toBeInTheDocument();
  });
  it('renders actual nested paths, including prototype-like names, without property pollution',()=>{
    const select=vi.fn();
    render(<FileTree files={['pkg/models.py','__proto__/safe.py','constructor/prototype/main.py']} onSelect={select}/>);
    expect(screen.getByText('pkg')).toBeVisible();
    fireEvent.click(screen.getByRole('button',{name:'__proto__/safe.py'}));
    expect(select).toHaveBeenCalledWith('__proto__/safe.py');
    expect(screen.getByRole('button',{name:'constructor/prototype/main.py'})).toBeInTheDocument();
    expect(({} as {safe?:unknown}).safe).toBeUndefined();
  });
  it('imports and previews before enabling analysis, without implicitly creating a migration',async()=>{
    const fetch=vi.fn(async(input:string,options?:RequestInit)=>({ok:true,json:async()=>{
      if(input.endsWith('/fixtures'))return {items:[]};
      if(input.endsWith('/projects/import/zip')){expect(options?.body).toBeInstanceOf(FormData);return {id:'project-1',name:'shop'};}
      if(input.includes('/inventory'))return {id:'project-1',name:'shop',file_count:2,python_files:1,files:[{path:'main.py',sha256:'abc',bytes:10},{path:'data/demo.json',sha256:'def',bytes:2}],archive_bytes:123,language:'python',trust_status:'awaiting_code_review',original_integrity:{status:'verified'}};
      if(input.includes('/source'))return {source:'print 1\n',binary:false};
      throw new Error('Unexpected unit request '+input);
    }}));
    vi.stubGlobal('fetch',fetch);
    const cache=new QueryClient({defaultOptions:{queries:{retry:false}}});
    render(<QueryClientProvider client={cache}><MemoryRouter><NewMigration/></MemoryRouter></QueryClientProvider>);
    expect(screen.getByRole('button',{name:'Démarrer l’analyse'})).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Archive ZIP'),{target:{files:[new File(['zip'],'shop.zip',{type:'application/zip'})]}});
    fireEvent.click(screen.getByRole('button',{name:'Importer et inspecter'}));
    expect(await screen.findByRole('heading',{name:'Projet importé'})).toBeVisible();
    await waitFor(()=>expect(screen.getByRole('button',{name:'Démarrer l’analyse'})).toBeEnabled());
    fireEvent.click(screen.getByRole('button',{name:'main.py'}));
    expect(await screen.findByText('print 1')).toBeVisible();
    expect(fetch.mock.calls.some(([url])=>String(url).includes('/migrations'))).toBe(false);
  });
});
