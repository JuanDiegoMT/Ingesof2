(function(root){
  'use strict';
  const items = r => {if(!r || !Array.isArray(r.items)) throw new Error('Respuesta API inválida'); return r.items;};
  const number = v => v === null || v === undefined || v === '' || !Number.isFinite(Number(v)) ? null : Number(v);
  const stats = rows => {const a=rows.map(r=>number(r.average_price_cop_kg)).filter(v=>v!==null);return a.length?{min:Math.min(...a),max:Math.max(...a),mean:a.reduce((s,v)=>s+v,0)/a.length,latest:a[a.length-1]}:null;};
  class Agricola {
    constructor(http){this.http=http;}
    async farms(){return items(await this.http.get('/api/v2/farms'));}
    async market(){const r=await this.http.get('/api/v2/market/prices?limit=500');return {...r,items:items(r).slice().sort((a,b)=>a.start_date.localeCompare(b.start_date))};}
    async farm(id){const b='/api/v2/farms/'+encodeURIComponent(id);const [plots,cycles,sensors,finance]=await Promise.all([this.http.get(b+'/plots'),this.http.get(b+'/crop-cycles'),this.http.get(b+'/sensors'),this.http.get(b+'/financial-summary')]);return {plots:items(plots),cycles:items(cycles),sensors:items(sensors),finance};}
    async observations(farm,sensor){return items(await this.http.get('/api/v2/farms/'+encodeURIComponent(farm)+'/sensors/'+encodeURIComponent(sensor)+'/observations?limit=100'));}
  }
  const api={Agricola,number,stats}; if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.AgroAgricola=api;
})(globalThis);
