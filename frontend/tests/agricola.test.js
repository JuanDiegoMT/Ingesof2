const test=require('node:test'), assert=require('node:assert/strict');
const {Agricola,number,stats}=require('../js/agricola.js');
test('null is not zero',()=>{assert.equal(number(null),null);assert.equal(number('0'),0);});
test('market statistics',()=>assert.deepEqual(stats([{average_price_cop_kg:10},{average_price_cop_kg:20}]),{min:10,max:20,mean:15,latest:20}));
test('empty market',()=>assert.equal(stats([]),null));
test('farm route isolation and empty arrays',async()=>{const calls=[];const api=new Agricola({get:async p=>{calls.push(p);return {items:[],totals_by_currency:[]};}});const r=await api.farm(6);assert.equal(r.sensors.length,0);assert.equal(calls.length,4);assert.ok(calls.every(p=>p.startsWith('/api/v2/farms/6/')));});
test('market sorted chronologically',async()=>{const api=new Agricola({get:async()=>({items:[{start_date:'2026-07-01'},{start_date:'2026-05-01'}]})});assert.equal((await api.market()).items[0].start_date,'2026-05-01');});
test('observation endpoint',async()=>{const api=new Agricola({get:async p=>{assert.equal(p,'/api/v2/farms/6/sensors/2/observations?limit=100');return {items:[]};}});assert.deepEqual(await api.observations(6,2),[]);});
test('reject malformed response',async()=>{await assert.rejects(new Agricola({get:async()=>({})}).farms());});
