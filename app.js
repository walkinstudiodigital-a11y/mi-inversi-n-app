const EUR=new Intl.NumberFormat('es-ES',{style:'currency',currency:'EUR'});
const PCT=new Intl.NumberFormat('es-ES',{style:'percent',minimumFractionDigits:2,maximumFractionDigits:2});
const fmt=n=>EUR.format(n), pct=n=>PCT.format(n);
const lots=[{date:'2025-06-23',amount:9000,ticker:'VUAA'},{date:'2025-06-23',amount:2500,ticker:'AAPL'},{date:'2025-06-23',amount:2000,ticker:'NVDA'},{date:'2025-06-23',amount:1500,ticker:'TSLA'},{date:'2026-01-12',amount:1800,ticker:'VUAA'},{date:'2026-01-12',amount:500,ticker:'AAPL'},{date:'2026-01-12',amount:400,ticker:'NVDA'},{date:'2026-01-12',amount:300,ticker:'TSLA'}];
const names={VUAA:'Vanguard S&P 500',AAPL:'Apple',NVDA:'NVIDIA',TSLA:'Tesla'};
const nearest=(arr,date)=>{for(let i=arr.length-1;i>=0;i--)if(arr[i].date<=date)return arr[i];return null};
function loadSeries(data){
 const sets=Object.values(data.assets).map(a=>new Set(a.prices.map(p=>p.date)));
 const dates=[...sets[0]].filter(d=>sets.every(s=>s.has(d))&&data.fx[d]).sort().filter(d=>d>='2025-06-23');
 const shares={VUAA:0,AAPL:0,NVDA:0,TSLA:0},divCash={VUAA:0,AAPL:0,NVDA:0,TSLA:0};
 const bought=new Set(), divs=Object.fromEntries(Object.keys(shares).map(k=>[k,data.assets[k].dividends||[]]));
 const fxAt=d=>{const x=nearest(Object.entries(data.fx).map(([date,v])=>({date,...v})),d);return x?.USD||1};
 const pricesAt=(ticker,d)=>nearest(data.assets[ticker].prices,d);
 const history=[];
 for(const date of dates){
   for(const lot of lots.filter(x=>x.date===date&&!bought.has(x.ticker+'-'+x.date))){
     const p=pricesAt(lot.ticker,date);if(!p)continue;
     const fx=lot.ticker==='VUAA'?1:fxAt(date);
     shares[lot.ticker]+=lot.amount*fx/p.close;
     bought.add(lot.ticker+'-'+date);
   }
   for(const t of Object.keys(shares)){
     for(const dv of divs[t].filter(x=>x.date===date)){
       // Yahoo historical prices are split-adjusted; share quantities therefore remain in current-share units.
       divCash[t]+=shares[t]*dv.amount/(t==='VUAA'?1:fxAt(date));
     }
   }
   let total=0,positions={};
   for(const t of Object.keys(shares)){
     const p=pricesAt(t,date);if(!p)continue;
     const value=shares[t]*p.close/(t==='VUAA'?1:fxAt(date))+divCash[t];
     positions[t]=value;total+=value;
   }
   if(total>0)history.push({date,total,positions});
 }
 return {history,shares,divCash};
}
function drawChart(points){
 const svg=document.querySelector('#performance-chart');if(!svg||!points.length)return;
 const W=340,H=142,vals=points.map(x=>x.total),min=Math.min(...vals),max=Math.max(...vals),span=max-min||1;
 const coords=vals.map((v,i)=>[i/(Math.max(1,vals.length-1))*W,H-8-(v-min)/span*(H-20)]);
 const path=coords.map((p,i)=>(i?'L':'M')+p[0].toFixed(2)+' '+p[1].toFixed(2)).join(' ');
 svg.innerHTML='<defs><linearGradient id="portfolio-fill" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#159b68" stop-opacity=".2"/><stop offset="1" stop-color="#159b68" stop-opacity="0"/></linearGradient></defs><path d="'+path+' L'+W+' '+H+' L0 '+H+'Z" fill="url(#portfolio-fill)"/><path d="'+path+'" fill="none" stroke="#159b68" stroke-width="2.5" vector-effect="non-scaling-stroke"/>';
}
function render(data){
 const {history,shares,divCash}=loadSeries(data);if(!history.length)throw Error('No hay histórico disponible');
 const last=history.at(-1),prev=history.at(-2)||last,invested=18000,profit=last.total-invested,day=last.total-prev.total;
 const flows=[{date:'2025-06-22',value:-15000},{date:'2026-01-12',value:-3000},{date:last.date,value:last.total}];
 const dayCount=(a,b)=>(new Date(b+'T00:00:00Z')-new Date(a+'T00:00:00Z'))/86400000;
 let lo=-0.99,hi=5;for(let i=0;i<120;i++){const rate=(lo+hi)/2;const npv=flows.reduce((s,f)=>s+f.value/Math.pow(1+rate,dayCount(flows[0].date,f.date)/365),0);if(npv>0)lo=rate;else hi=rate;}const annualized=(lo+hi)/2;
 const put=(id,value)=>document.querySelectorAll('[id=\"'+id+'\"]').forEach(el=>el.textContent=value);
 put('balance',fmt(last.total));put('capital-label','Capital aportado · '+fmt(invested));
 put('profit-value',(profit>=0?'+':'')+fmt(profit));const indicator=document.getElementById('profit-percent');if(indicator){indicator.textContent=(profit>=0?'↑ ':'↓ ')+pct(Math.abs(profit/invested));indicator.classList.toggle('positive',profit>=0);indicator.classList.toggle('negative',profit<0);}put('annualized-return',pct(annualized)+' anualizada');
 put('day-change',(day>=0?'+':'')+fmt(day)+' hoy');
 put('data-updated','Datos actualizados · '+new Date(data.updatedAt).toLocaleString('es-ES',{dateStyle:'medium',timeStyle:'short'}));
 put('portfolio-total',fmt(last.total));put('portfolio-profit',(profit>=0?'+':'')+fmt(profit));
 const dateLabel=new Date(last.date+'T12:00:00').toLocaleDateString('es-ES',{day:'numeric',month:'short',year:'numeric'});put('last-date','Último cierre · '+dateLabel);
 const map={VUAA:'VUAA',AAPL:'AAPL',NVDA:'NVDA',TSLA:'TSLA'};
 for(const t of Object.keys(map)){
   const v=last.positions[t]||0,invest=lots.filter(x=>x.ticker===t).reduce((s,x)=>s+x.amount,0);
   put('value-'+t,fmt(v));put('gain-'+t,(v-invest>=0?'+':'')+fmt(v-invest));put('pct-'+t,pct((v-invest)/invest));
   put('shares-'+t,new Intl.NumberFormat('es-ES',{maximumFractionDigits:6}).format(shares[t])+' títulos');
 }
 drawChart(history);
 const list=document.getElementById('purchases-list');if(list){list.innerHTML=lots.map(l=>{const p=pricesAt(l.ticker,l.date),fx=l.ticker==='VUAA'?1:fxAt(l.date),qty=l.amount*fx/p.close;return '<div class=\"asset\"><span class=\"ticker\">↗</span><div class=\"assetname\"><b>Compra '+names[l.ticker]+'</b><small>'+new Date(l.date+'T12:00:00').toLocaleDateString('es-ES',{day:'numeric',month:'long',year:'numeric'})+' · '+p.close.toFixed(2)+' '+(l.ticker==='VUAA'?'EUR':'USD')+'</small><small>'+new Intl.NumberFormat('es-ES',{maximumFractionDigits:6}).format(qty)+' títulos</small></div><div class=\"value\"><b>'+fmt(l.amount)+'</b><small>Invertido</small></div></div>';}).join('');}
 const activity=document.getElementById('market-status');if(activity)activity.textContent='Datos históricos cargados · '+history.length+' sesiones';
 window.portfolioHistory=history;
}
fetch('./data/market-data.json?'+Date.now()).then(r=>{if(!r.ok)throw Error('No se pudo cargar el histórico');return r.json()}).then(render).catch(err=>{console.error(err);const e=document.getElementById('market-status');if(e)e.textContent='Datos de mercado temporalmente no disponibles'});
