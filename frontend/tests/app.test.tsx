import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../src/App';

function mount(path='/') { const client=new QueryClient({defaultOptions:{queries:{retry:false}}});return render(<QueryClientProvider client={client}><MemoryRouter initialEntries={[path]}><App/></MemoryRouter></QueryClientProvider>); }
beforeEach(()=>{vi.stubGlobal('fetch',vi.fn(async(input: string)=>({ok:true,json:async()=>input.includes('/settings')?{provider:'groq',model:'',llm_configured:false,sandbox_available:false,max_tokens:30000}:{items:[]}})));});

describe('Connected application states',()=>{
  it('distinguishes trusted fixtures, interpreter versions and local execution limits',async()=>{
    vi.stubGlobal('fetch',vi.fn(async(input:string)=>({ok:true,json:async()=>input.includes('/settings')?{provider:'groq',model:'test-only',llm_configured:true,sandbox_available:true,max_tokens:30000,runner:{name:'local',available:true,isolated:false},python_versions:{'2.7':{available:true,version:[2,7,18]},'3':{available:true,version:[3,14,0]}}}:{items:[{id:'semantics',approved:true}]}})));
    mount('/new');
    expect(await screen.findByText('2.7.18')).toBeInTheDocument();
    expect(screen.getByText(/Projet externe non fiable/)).toBeInTheDocument();
    expect(screen.getByText(/subprocess et venv/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button',{name:'Fixture approuvée'}));
    expect(screen.getByLabelText('Fixture de confiance')).toHaveValue('semantics');
    expect(screen.queryByText(/Projet externe non fiable/)).not.toBeInTheDocument();
  });
  it('shows empty dashboard without invented metrics',async()=>{mount();expect(await screen.findByText('Votre première migration commence ici')).toBeInTheDocument();expect(screen.getByText('Aucune donnée de démonstration injectée.')).toBeInTheDocument();});
  it('shows import form and unavailable sandbox',async()=>{mount('/new');expect(screen.getByLabelText('Archive ZIP')).toBeInTheDocument();expect(await screen.findByText('Non configuré')).toBeInTheDocument();fireEvent.click(screen.getByRole('button',{name:'GitHub public'}));expect(screen.getByLabelText('URL GitHub')).toBeInTheDocument();});
  it('shows empty migrations',async()=>{mount('/migrations');expect(await screen.findByText('Aucune migration')).toBeInTheDocument();});
  it('requires project selection before creating experiment',async()=>{mount('/research');expect(screen.getByRole('button',{name:'Créer les exécutions A/B/C/D/E'})).toBeDisabled();expect(await screen.findByText('Aucune expérience')).toBeInTheDocument();});
  it('explains verdict limits',async()=>{mount('/guide');expect(screen.getByText('Comprendre les verdicts')).toBeInTheDocument();expect(screen.getByLabelText('Jeton API de la plateforme')).toHaveAttribute('type','password');});
  it('surfaces API errors',async()=>{vi.stubGlobal('fetch',vi.fn(async()=>({ok:false,json:async()=>({detail:'API indisponible'})})));mount('/migrations');expect((await screen.findAllByRole('alert')).length).toBeGreaterThan(0);});
});
