import { Background, Controls, ReactFlow, type Edge, type Node } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import {useQuery} from '@tanstack/react-query';
import {api} from '../services/api';
import type {Progress} from '../types';

const stages = ['Legacy Analyst', 'Regression Verifier · baseline', 'Migration Planner', 'Validation humaine', 'Code Transformer', 'Regression Verifier', 'Rapport final'];
const nodes: Node[] = stages.map((label, i) => ({ id: String(i), position: { x: i < 4 ? i * 245 : (6 - i) * 245, y: i < 4 ? 30 : 180 }, data: { label }, type: i === 0 ? 'input' : i === 6 ? 'output' : 'default' }));
const edges: Edge[] = stages.slice(1).map((_, i) => ({ id: `e${i}`, source: String(i), target: String(i + 1), type: 'smoothstep' }));
edges.push({ id: 'feedback', source: '5', target: '4', label: 'Échec · corriger', type: 'smoothstep', style: { stroke: '#f6b66b' } });
edges.push({ id: 'replan', source: '5', target: '2', label: 'Replanifier', type: 'smoothstep', style: { stroke: '#a78bfa' } });

export default function AgentGraph({ active, migrationId }: { active?: string; migrationId?:string }) {
  const progress=useQuery({queryKey:['progress',migrationId],queryFn:()=>api<Progress>(`/migrations/${migrationId}/progress`),enabled:!!migrationId});
  active=progress.data?.active_agent||active;
  const key: Record<string, string[]> = { legacy_analyst: ['0'], migration_planner: ['2'], code_transformer: ['4'], regression_verifier: ['5'], approval: ['3'] };
  return <div className="graph"><ReactFlow nodes={nodes.map(node => ({ ...node, className: key[active || '']?.includes(node.id) ? 'active-node' : '' }))} edges={edges} fitView minZoom={0.35} maxZoom={1.4} nodesDraggable={false}><Background gap={24} /><Controls showInteractive={false} /></ReactFlow></div>;
}
