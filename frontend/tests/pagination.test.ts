import {beforeEach,expect,it,vi} from 'vitest';
import {allEvents,allItems} from '../src/services/api';

beforeEach(()=>sessionStorage.clear());

it('retains the final regression event beyond the first 200 events',async()=>{
 const fetch=vi.fn(async(input:string)=>({ok:true,json:async()=>input.endsWith('after=0')?Array.from({length:200},(_,i)=>({id:i+1,kind:'tool'})):[{id:201,kind:'regression'}]}));
 vi.stubGlobal('fetch',fetch);
 const events=await allEvents<{id:number;kind:string}>('/migrations/test/events');
 expect(events).toHaveLength(201);
 expect(events.at(-1)).toEqual({id:201,kind:'regression'});
 expect(fetch).toHaveBeenLastCalledWith('/api/v1/migrations/test/events?after=200',expect.anything());
});

it('counts migrations on the second page instead of stopping at 200',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(input:string)=>({ok:true,json:async()=>({items:input.includes('offset=0')?Array.from({length:200},(_,id)=>({id})):[{id:200}]})})));
 expect((await allItems<{id:number}>('/migrations?summary=true')).items).toHaveLength(201);
});
