import type { Settings } from '../types';

export default function RunnerInfo({settings}: {settings?: Settings}) {
  const runner = settings?.runner;
  return <section className="panel" aria-label="Configuration du runner">
    <h3>Environnement d’exécution</h3>
    <div className="config-row"><span>Runner configuré</span><strong>{runner?.name || 'Non renseigné'}</strong></div>
    <div className="config-row"><span>Disponibilité technique</span><strong>{runner?.available ? 'Disponible' : 'Indisponible'}</strong></div>
    <div className="config-row"><span>Fournisseur</span><strong>{settings?.provider || '—'}</strong></div>
    <div className="config-row"><span>Modèle</span><strong>{settings?.model || 'Non configuré'}</strong></div>
    {Object.entries(settings?.python_versions || {}).map(([target, info]) => <div className="config-row" key={target}>
      <span>Python {target}</span><strong title={info.path}>{info.available ? info.version?.join('.') : 'Absent'}</strong>
    </div>)}
    <div className="config-row"><span>Budget de tokens</span><strong>{settings?.max_tokens.toLocaleString('fr-FR') || '—'}</strong></div>
    {runner?.name === 'local' && <div className="alert">Le mode local utilise votre ordinateur. subprocess et venv ne sont pas une isolation de sécurité équivalente à Docker. Seules les fixtures auditées et les versions exactes de projets explicitement revues par un développeur peuvent être exécutées.</div>}
    {runner?.name === 'static' && <div className="alert">Analyse sans exécution : aucun résultat de tests fonctionnels ne peut être validé.</div>}
    {runner?.name === 'remote' && <div className="alert">Exécution distante préparée, non opérationnelle et non testée. Aucun envoi automatique.</div>}
    {!settings?.llm_configured && <div className="alert">Configurez le fournisseur et le modèle dans le fichier .env du backend pour activer les décisions IA.</div>}
  </section>;
}
