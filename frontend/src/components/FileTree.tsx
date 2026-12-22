import {FileCode2, Folder} from 'lucide-react';

type Node = {path:string;name:string;file:boolean;children:Record<string,Node>};
export default function FileTree({files,selected,onSelect,label='Fichiers du projet'}:{files:string[];selected?:string;onSelect:(file:string)=>void;label?:string}){
  const root:Node={path:'',name:'',file:false,children:Object.create(null)};
  for(const file of files){let node=root;const parts=file.split('/');parts.forEach((part,index)=>{
    const path=parts.slice(0,index+1).join('/');
    node.children[part] ||= {name:part,path,file:index===parts.length-1,children:Object.create(null)};
    node=node.children[part];
  });}
  function children(node:Node){return Object.values(node.children).sort((a,b)=>Number(a.file)-Number(b.file)||a.name.localeCompare(b.name)).map(child=><li key={child.path}>{child.file?<button type="button" className={`tree-file ${selected===child.path?'selected':''}`} title={child.path} aria-label={child.path} onClick={()=>onSelect(child.path)}><FileCode2 size={14}/><span>{child.name}</span></button>:<details open><summary><Folder size={14}/>{child.name}</summary><ul>{children(child)}</ul></details>}</li>);}
  return <nav className="project-tree" aria-label={label}><ul>{children(root)}</ul></nav>;
}
