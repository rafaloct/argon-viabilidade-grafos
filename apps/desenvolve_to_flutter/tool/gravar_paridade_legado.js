// Grava o comportamento REAL da interface anterior (/legado) para o teste de
// paridade: campos digitados -> pedido montado pelo JS -> respostas do motor ->
// texto exibido em cada análise. Só dados sintéticos; nada é gravado no servidor
// (o `persist` é retirado do pedido).
//
// Uso, com a API local em 8011 (uvicorn src.api:app --port 8011):
//   for i in 0 1 2 3; do node tool/gravar_paridade_legado.js $i /tmp/leg & done; wait
//   curl -s localhost:8011/documentos/checklist > /tmp/leg_checklist.json
//   python3 tool/juntar_paridade.py /tmp/leg
const {chromium}=require('playwright');const fs=require('fs');const [,,PARTE,SAIDA]=process.argv;
const C={base:{},prejuizo:{precoVenda:'1.5'},limiar:{precoVenda:'2.03'},financia_tudo:{pctFinanciamento:'100'},zeros:{pctFinanciamento:'0',taxaJuros:'0',pctGiroAssociado:'0',coefMP:'0',aliquotaICMS:'0',aliquotaPIS:'0'},
sem_investimento:{maquinas:'0',obras:'0',moveis:'0',terrenoRealizado:'0'},capex_alto:{maquinas:'3000000',obras:'2000000'},capacidade_minima:{capacidade:'1'},mp_zero:{precoMP:'0'},
icms_st:{aplicarIcmsSt:true,pctVendasInterestaduais:'45',mvaAjustadaPct:'50',aliquotaIcmsInternaDestino:'18',aliquotaIcmsInterestadual:'7',cnaePrincipal:'10.11-2-01',regimeTributario:'lucro_real',icmsCreditoDetalhado:true,csllEmCaixa:true},
simples_iva:{regimeTributario:'simples_anexo_ii',regimeConsumo:'iva_dual_transicao',metodoTma:'wacc',proLaboreClassificacao:'fixo',produtoCestaBasica:'sim'},
presumido_fco:{regimeTributario:'lucro_presumido',regimeConsumo:'iva_dual',programaFomento:'FCO',municipio:'Mateiros',setor:'AGROPECUARIA',utilidadesAdicionais:'12000',dataDocumento:'2026-05-10',garantiasBancarias:'Aval; Hipoteca do galpão'},
itens:{cnpjCpf:'11144477735',_itens:[['Câmara fria','maquinas_equipamentos','2','35000.5'],['Utilitário','veiculo','1','90000']],_pessoal:[['Operador','3','1900','MOD'],['Gerente','1','4200','MOI']],socioTipoImovel:'rural',socioPossuiCar:'sim',socioEmbargos:'nao',socioLicenca:''},
modelo:{_preset:'mel_abelhas',regimeTributario:'simples_anexo_ii'}};
(async()=>{const b=await chromium.launch();const nomes=Object.keys(C).filter((_,i)=>i%4==PARTE);const out={};
for(const n of nomes){const p=await b.newPage();p.on('dialog',d=>d.accept());const R={};let pedido=null;
p.on('response',async r=>{const u=new URL(r.url());if(r.request().method()==='POST'&&!u.search.includes('persist')){try{
// A resposta do cálculo da abertura pode chegar depois da deste caso.
if(u.pathname==='/projects/evaluate'&&pedido&&JSON.stringify(JSON.parse(r.request().postData()).inputs)!==pedido)return;
R[u.pathname]=await r.json()}catch(e){}}});
await p.route('**/projects/evaluate?*',async x=>{const q=x.request();const r=await x.fetch({url:q.url().split('?')[0]});R['/projects/evaluate']=await r.json();await x.fulfill({response:r})});
await p.goto('http://localhost:8011/legado',{waitUntil:'load'});await p.waitForTimeout(2500);
// A tela não calcula sem regime escolhido; onde o caso não diz, vale a convenção da planilha.
const c={...C[n],regimeTributario:C[n].regimeTributario||'legado'};
out[n]=await p.evaluate(async([c])=>{
 const set=(id,v)=>{const e=document.getElementById(id);if(!e)throw Error(id);if(e.type==='checkbox')e.checked=v;else e.value=v};
 set('razaoSocial','Projeto de exemplo');
 if(c._preset){const s=document.getElementById('trilhaPreset');for(let i=0;i<20&&s.options.length<3;i++)await new Promise(r=>setTimeout(r,200));s.value=c._preset;s.dispatchEvent(new Event('change',{bubbles:true}));await new Promise(r=>setTimeout(r,800));if(typeof trilhaSyncToEngine==='function')trilhaSyncToEngine()}
 for(const [k,v] of Object.entries(c)){if(k[0]!=='_')set(k,v)}
 for(const [d,cat,q,v] of c._itens||[]){addItemInvestimento();const t=[...document.querySelectorAll('.item-descricao')].at(-1).closest('tr');t.querySelector('.item-descricao').value=d;t.querySelector('.item-categoria').value=cat;t.querySelector('.item-quantidade').value=q;t.querySelector('.item-valor').value=v}
 for(const [f,q,s,tp] of c._pessoal||[]){addQuadroPessoal();const t=[...document.querySelectorAll('.pessoal-funcao')].at(-1).closest('tr');t.querySelector('.pessoal-funcao').value=f;t.querySelector('.pessoal-quantidade').value=q;t.querySelector('.pessoal-salario').value=s;t.querySelector('.pessoal-tipo').value=tp}
 return {campos:c,payload:getSimulatorInputs()}},[c]);
const o=out[n];pedido=JSON.stringify(o.payload);
// A prévia da abertura já respondeu; daqui em diante só valem as respostas deste caso.
await p.waitForLoadState('networkidle');for(const k in R)delete R[k];
await p.evaluate(()=>evaluateProject());await p.waitForTimeout(1500);
await p.evaluate(async()=>{await Promise.all([runSensitivityAnalysis(),runMonteCarlo(),requestSocioPreCheck(),generateEFNOCampos()]);renderLiberacaoChecklist();renderTrilhaResult(lastEvaluatedResult,false)});
await p.waitForTimeout(3500);
o.textos=await p.evaluate(()=>{const g=e=>{const o=[];const w=document.createTreeWalker(e,NodeFilter.SHOW_TEXT);while(w.nextNode()){if(['SCRIPT','STYLE','OPTION'].includes(w.currentNode.parentElement.tagName))continue;const t=w.currentNode.textContent.trim();if(t)o.push(t)}return o};
 const r={};for(const e of document.querySelectorAll('[id^=statementView],#tornadoResults,#mcResults,#trilhaVerdict,#trilhaKpis,#trilhaKPIs,#credReviewPanel,#socioResult,#liberacaoContent,#tab-liberacao,#policyScoreBadge,#policyDetailsText,#kpiVPL,#kpiTIR,#kpiPayback,#kpiInvestimento,#kpiFinanciamento,#kpiPEF'))r[e.id]=g(e);return r});
o.respostas=R;await p.close()}
fs.writeFileSync(`${SAIDA}_${PARTE}.json`,JSON.stringify(out));await b.close()})().catch(e=>{console.log('FALHA',PARTE,e.message.slice(0,500));process.exit(1)})
