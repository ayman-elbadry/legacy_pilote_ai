const BASE = import.meta.env.VITE_API_URL || '/api/v1';

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = sessionStorage.getItem('legacypilot-token');
  const headers = new Headers(options.headers);
  if (token) headers.set('Authorization', `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type', 'application/json');
  const response = await fetch(BASE + path, { ...options, headers });
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail));
  }
  return response.json() as Promise<T>;
}

export const post = <T,>(path: string, body?: unknown) => api<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) });

export async function allItems<T>(path: string): Promise<{items:T[]}> {
  const items:T[]=[];
  for(let offset=0;;offset+=200){
    const page=await api<{items:T[]}>(`${path}${path.includes('?')?'&':'?'}limit=200&offset=${offset}`);
    items.push(...page.items);
    if(page.items.length<200)return {items};
  }
}

export async function allEvents<T extends {id:number}>(path:string):Promise<T[]> {
  const items:T[]=[];
  let cursor=0;
  for(;;){
    const page=await api<T[]>(`${path}?after=${cursor}`);
    if(!page.length)return items;
    items.push(...page);
    const next=page[page.length-1].id;
    if(next<=cursor)throw new Error('Le journal ne progresse pas. Actualisez la page.');
    cursor=next;
    if(page.length<200)return items;
  }
}

export async function download(path: string, name: string) {
  const token = sessionStorage.getItem('legacypilot-token');
  const response = await fetch(BASE + path, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!response.ok) throw new Error('Le téléchargement a échoué');
  const url = URL.createObjectURL(await response.blob());
  const anchor = document.createElement('a'); anchor.href = url; anchor.download = name; anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
