(() => {
  "use strict";
  const API = window.AGRODECIDE_V2_API_URL || "http://127.0.0.1:8001";
  const state = { token: null, user: null, farms: [], farmId: null };
  const $ = id => document.getElementById(id);
  const esc = value => String(value ?? "—").replace(/[&<>"']/g, c => ({ "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;" }[c]));
  const money = (value, currency) => value == null ? "—" : new Intl.NumberFormat("es-CO", { style:"currency", currency:currency || "COP", maximumFractionDigits:0 }).format(Number(value));
  const fmtDate = value => { if (!value) return "—"; const d = new Date(String(value).slice(0,10) + "T12:00:00"); return Number.isNaN(d.getTime()) ? String(value) : new Intl.DateTimeFormat("es-CO",{day:"2-digit",month:"short",year:"numeric"}).format(d); };
  $("today-label").textContent = new Intl.DateTimeFormat("es-CO",{weekday:"long",day:"numeric",month:"long"}).format(new Date());

  class ApiError extends Error { constructor(status, code, message) { super(message || "Error HTTP " + status); this.status=status; this.code=code; } }
  async function api(path, options={}) {
    const headers = { Accept:"application/json" };
    if (options.body !== undefined) headers["Content-Type"]="application/json";
    if (state.token) headers.Authorization="Bearer " + state.token;
    let response;
    try { response=await fetch(API+path,{...options,headers,cache:"no-store"}); }
    catch { throw new Error("No se pudo conectar con la API v2. Comprueba el backend y la configuración CORS."); }
    const raw=await response.text(); let data=null;
    if (raw) { try { data=JSON.parse(raw); } catch { data={message:raw}; } }
    if (response.status===401 && state.token) { logout(); throw new ApiError(401,"sesion_expirada","La sesión expiró. Inicia sesión nuevamente."); }
    if (!response.ok) throw new ApiError(response.status,data?.error?.codigo,data?.error?.mensaje || data?.message);
    return data;
  }
  function setLoginMessage(message) { $("login-message").textContent=message || ""; }
  function showApp() { $("login-screen").hidden=true; $("app-shell").hidden=false; }
  function logout() { state.token=null;state.user=null;state.farms=[];state.farmId=null;$("app-shell").hidden=true;$("login-screen").hidden=false;setLoginMessage("");$("password").value=""; }
  function globalMessage(message,error=false) { $("global-message").textContent=message || "";$("global-message").style.color=error?"#b34236":"#397052"; }

  $("login-form").addEventListener("submit",async event=>{
    event.preventDefault(); const button=$("login-button");button.disabled=true;button.textContent="Validando…";setLoginMessage("");
    try {
      const result=await api("/api/v2/auth/login",{method:"POST",body:JSON.stringify({correo:$("email").value.trim(),contrasena:$("password").value})});
      if (!result || !result.access_token) throw new Error("La API no devolvió un token de acceso.");
      state.token=result.access_token;
      await loadWorkspace();
    } catch(error) { setLoginMessage(error.message); }
    finally { button.disabled=false;button.textContent="Entrar a AgroDecide"; }
  });
  $("logout-button").addEventListener("click",logout);
  $("farm-select").addEventListener("change",async event=>{state.farmId=Number(event.target.value);await loadDashboard();});
  $("mobile-menu").addEventListener("click",()=>$("sidebar").classList.toggle("open"));
  document.querySelectorAll("[data-view]").forEach(button=>button.addEventListener("click",()=>navigate(button.dataset.view)));
  document.querySelectorAll("[data-go]").forEach(button=>button.addEventListener("click",()=>navigate(button.dataset.go)));

  async function loadWorkspace() {
    const results=await Promise.all([api("/api/v2/auth/me"),api("/api/v2/farms")]);
    state.user=results[0];state.farms=results[1].items || [];
    $("user-name").textContent=state.user.full_name || state.user.username || "Agricultor";
    $("user-email").textContent=state.user.email || "";
    $("user-avatar").textContent=($("user-name").textContent.trim()[0] || "A").toUpperCase();
    $("welcome-title").textContent="Hola, "+($("user-name").textContent.split(" ")[0] || "agricultor")+".";
    showApp();
    if (!state.farms.length) {
      $("farm-select").innerHTML='<option value="">Sin fincas asociadas</option>';
      globalMessage("Tu usuario no tiene una finca asociada. Solicita que te agreguen como miembro de una finca.",true);
      $("metric-plots").textContent="0";$("metric-cycles").textContent="0";$("metric-income").textContent="—";$("metric-expenses").textContent="—";
      $("cycle-preview").innerHTML='<p class="empty-state">No hay una finca para consultar.</p>';
      $("currency-preview").innerHTML='<p class="empty-state">No hay información financiera.</p>';
      return;
    }
    $("farm-select").innerHTML=state.farms.map(f=>'<option value="'+f.farm_id+'">'+esc(f.farm_name)+'</option>').join("");
    state.farmId=state.farms[0].farm_id;$("farm-select").value=String(state.farmId);
    await loadDashboard();
  }

  async function loadDashboard() {
    globalMessage("");$("farm-location").textContent=state.farms.find(f=>f.farm_id===state.farmId)?.farm_name || "Finca activa";
    $("cycle-preview").innerHTML='<div class="skeleton"></div><div class="skeleton"></div>';
    $("currency-preview").innerHTML='<div class="skeleton"></div>';
    try {
      const base="/api/v2/farms/"+state.farmId;
      const [farm,plots,cycles,summary]=await Promise.all([api(base),api(base+"/plots"),api(base+"/crop-cycles"),api(base+"/financial-summary")]);
      $("metric-plots").textContent=(plots.items||[]).length;
      $("metric-cycles").textContent=(cycles.items||[]).length;
      const totals=summary.totals_by_currency||[];
      if (totals.length===1) {
        $("metric-income").textContent=money(totals[0].income,totals[0].currency_code);
        $("metric-expenses").textContent=money(totals[0].expenses,totals[0].currency_code);
        $("metric-income-note").textContent=totals[0].currency_code;$("metric-expenses-note").textContent=totals[0].currency_code;
      } else if (totals.length>1) {
        $("metric-income").textContent=totals.length+" monedas";$("metric-expenses").textContent=totals.length+" monedas";
        $("metric-income-note").textContent="Consulta el detalle por moneda";$("metric-expenses-note").textContent="No se suman monedas distintas";
      } else { $("metric-income").textContent=money(0,"COP");$("metric-expenses").textContent=money(0,"COP"); }
      renderCycles(cycles.items||[]);renderCurrencies(totals);
      $("farm-location").textContent=[farm.municipality,farm.administrative_region,farm.country].filter(Boolean).join(", ") || farm.farm_name;
    } catch(error) {
      globalMessage(error.message,true);$("cycle-preview").innerHTML='<p class="error-state">No se pudo cargar la información.</p>';$("currency-preview").innerHTML='<p class="error-state">No se pudo cargar la información.</p>';
    }
  }
  function renderCycles(items) {
    if(!items.length){$("cycle-preview").innerHTML='<p class="empty-state">Todavía no hay ciclos de cultivo registrados.</p>';return;}
    $("cycle-preview").innerHTML=items.slice(0,5).map(c=>'<div class="data-row"><div><strong>'+esc(c.crop_name)+' · '+esc(c.variety_name)+'</strong><small>Parcela '+esc(c.plot_code||c.plot_id)+' · Siembra: '+fmtDate(c.planting_date)+'</small></div><span class="pill">'+esc(c.status||"Registrado")+'</span></div>').join("");
  }
  function renderCurrencies(items) {
    if(!items.length){$("currency-preview").innerHTML='<p class="empty-state">No hay movimientos financieros registrados.</p>';return;}
    $("currency-preview").innerHTML=items.map(x=>'<div class="data-row"><div><strong>'+esc(x.currency_code)+'</strong><small>Ingresos '+money(x.income,x.currency_code)+' · Gastos '+money(x.expenses,x.currency_code)+'</small></div><div class="data-value">'+money(x.profit,x.currency_code)+'<small>Utilidad</small></div></div>').join("");
  }

  const modules={
    crops:["Cultivos y ciclos","Consulta los cultivos, variedades y ciclos registrados.","PRODUCCIÓN"],
    harvests:["Cosechas","Consulta la producción recolectada y los pesos registrados.","PRODUCCIÓN"],
    activities:["Actividades y tareas","Organiza las labores realizadas y el trabajo pendiente.","OPERACIÓN"],
    inventory:["Inventario","Consulta productos, bodegas, existencias y movimientos.","OPERACIÓN"],
    finances:["Finanzas","Revisa ingresos, gastos, asignaciones y rentabilidad por moneda.","NEGOCIO"],
    sales:["Ventas y clientes","Consulta ventas agrícolas, clientes y pagos.","NEGOCIO"]
  };
  async function navigate(view) {
    $("sidebar").classList.remove("open");document.querySelectorAll("[data-view]").forEach(b=>b.classList.toggle("active",b.dataset.view===view));
    if(view==="dashboard"){$("dashboard-view").hidden=false;$("module-view").hidden=true;$("page-title").textContent="Resumen de la finca";$("breadcrumb").textContent="PANEL GENERAL";await loadDashboard();return;}
    const meta=modules[view];if(!meta)return;
    $("dashboard-view").hidden=true;$("module-view").hidden=false;$("page-title").textContent=meta[0];$("breadcrumb").textContent=meta[2];$("module-eyebrow").textContent=meta[2];$("module-title").textContent=meta[0];$("module-description").textContent=meta[1];$("module-content").innerHTML='<div class="skeleton"></div><div class="skeleton"></div>';
    try{await loadModule(view);}catch(error){$("module-content").innerHTML='<p class="error-state">'+esc(error.message)+'</p>';}
  }
  function renderTable(headers,rows) {
    if(!rows.length)return '<p class="empty-state">No hay registros para mostrar.</p>';
    return '<div style="overflow-x:auto"><table class="module-table"><thead><tr>'+headers.map(h=>'<th>'+esc(h)+'</th>').join("")+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(cell=>'<td>'+esc(cell)+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>';
  }
  async function loadModule(view) {
    const base="/api/v2/farms/"+state.farmId;
    if(view==="crops") {
      const [cycles,plots]=await Promise.all([api(base+"/crop-cycles"),api(base+"/plots")]);
      $("module-content").innerHTML='<h3>Ciclos de cultivo</h3>'+renderTable(["Cultivo","Variedad","Parcela","Siembra","Cosecha esperada","Estado"],(cycles.items||[]).map(c=>[c.crop_name,c.variety_name,c.plot_code||c.plot_id,fmtDate(c.planting_date),fmtDate(c.expected_harvest_date),c.status||"Registrado"]))+'<h3>Parcelas</h3>'+renderTable(["Código","Nombre","Área (ha)","Estado"],(plots.items||[]).map(p=>[p.plot_code,p.plot_name,p.area_hectares,p.is_active?"Activa":"Inactiva"]));return;
    }
    if(view==="finances") {
      const [summary,transactions,profit]=await Promise.all([api(base+"/financial-summary"),api(base+"/transactions"),api(base+"/crop-profitability")]);
      $("module-content").innerHTML='<h3>Balance por moneda</h3>'+renderTable(["Moneda","Ingresos","Gastos","Utilidad"],(summary.totals_by_currency||[]).map(x=>[x.currency_code,money(x.income,x.currency_code),money(x.expenses,x.currency_code),money(x.profit,x.currency_code)]))+'<h3>Transacciones</h3>'+renderTable(["Fecha","Categoría","Descripción","Valor","Tipo"],(transactions.items||[]).map(t=>[fmtDate(t.transaction_date),t.category_name,t.description,money(t.amount,t.currency_code),t.category_type]))+'<h3>Rentabilidad por ciclo</h3>'+renderTable(["Cultivo","Producción neta kg","Ingresos","Gastos asignados","Utilidad","Moneda"],(profit.items||[]).map(p=>[p.crop_name,p.actual_net_yield_kg,p.currency_code?money(p.sales_revenue,p.currency_code):"—",p.currency_code?money(p.allocated_expenses,p.currency_code):"—",p.currency_code?money(p.profit,p.currency_code):"—",p.currency_code||"—"]));return;
    }
    if(view==="harvests") {
      const cycles=await api(base+"/crop-cycles");
      const sets=await Promise.all((cycles.items||[]).map(async c=>({cycle:c,items:(await api("/api/v2/crop-cycles/"+c.crop_cycle_id+"/harvests")).items||[]})));
      const rows=sets.flatMap(s=>s.items.map(h=>[s.cycle.crop_name,fmtDate(h.harvest_date),h.gross_weight_kg,h.rejected_weight_kg,Number(h.gross_weight_kg)-Number(h.rejected_weight_kg)]));
      $("module-content").innerHTML='<h3>Historial de cosechas</h3>'+renderTable(["Cultivo","Fecha","Peso bruto kg","Rechazo kg","Peso neto kg"],rows);return;
    }
    const notes={
      activities:"La API v2 dispone de endpoints para actividades y tareas. La vista de consulta completa se implementará en la siguiente iteración.",
      inventory:"La API v2 dispone de endpoints para productos, bodegas, existencias y movimientos. La vista de consulta completa se implementará en la siguiente iteración.",
      sales:"La API v2 dispone de endpoints para ventas, clientes y pagos. La vista de consulta completa se implementará en la siguiente iteración."
    };
    $("module-content").innerHTML='<p class="empty-state">'+esc(notes[view])+'</p>';
  }
  // El token agrícola nunca se persiste en almacenamiento del navegador.
  showApp();$("app-shell").hidden=true;$("login-screen").hidden=false;
})();