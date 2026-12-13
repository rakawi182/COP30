# patch_geodata.py : summary cards, collapsible details, rounded numbers,
# ellipsoidal height h = H + N (EGM2008), coverage warnings, self-check.
# Needs geoid_EGM2008.gdf (ICGEM) next to this script or in Download (first run only).
# Open in Pydroid 3 and press Run. Embedded data is left untouched.
import glob, json, os, re, shutil, sys

FILE = ""  # optional: full path to the HTML file; empty = find it automatically

BEGIN, END = "<!--PATCH-UI-BEGIN-->", "<!--PATCH-UI-END-->"
JS = r"""<script>
(function(){
const g=id=>document.getElementById(id);
const el=(t,x,c)=>{const e=document.createElement(t);if(x!==undefined)e.textContent=x;if(c)e.className=c;return e};

// ---------- Reference values for the self-check ----------
// Recorded from the app on the phone (default point), 2026-12-13.
// The strings are exactly what the summary cards display. If a later patch
// changes rounding or a method on purpose, update this block and say why.
const REF={
  lat:-7.609444,lon:112.595556,rd:0.05,
  dem:'COP30_AOI24KM.asc',ngrids:17,nmodels:3,
  exp:[['Height H','554.5 m'],['Ellipsoidal height h','584.3 m'],['Geoid N (EGM2008)','29.80 m'],
       ['Slope','14.0°'],['Terrain correction','5.9 mGal'],['Simple Bouguer','-4.9 mGal'],
       ['Complete spherical Bouguer','157.0 mGal'],['Isostatic anomaly','0.9 mGal']]
};

const css=document.createElement('style');
css.textContent=`
:root{--wc:#a85a00;--er:#b3261e}
@media(prefers-color-scheme:dark){:root:not([data-theme="light"]){--wc:#f0b45a;--er:#ff8a80}}
:root[data-theme="dark"]{--wc:#f0b45a;--er:#ff8a80}
.kp{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;margin-bottom:12px}
.kp div{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:10px}
.kp b{display:block;font-size:22px;color:var(--ac)}
.kp span,.kp small{display:block;font-size:12px;color:var(--mut)}
details.card summary{cursor:pointer;font-weight:700;font-size:14px}
details.card table{margin-top:8px}
.wn{background:var(--card);border:1px solid var(--wc);border-left-width:4px;border-radius:10px;padding:10px;margin-bottom:12px;font-size:13px}
.wn b{display:block;margin-bottom:2px;color:var(--wc)}
.wn p{margin:4px 0}
.wn.ok{border-color:var(--bd);color:var(--mut)}
table.ck{font-size:12px}
table.ck td:first-child{width:auto}
table.ck td{font-family:inherit}
table.ck td:last-child{white-space:nowrap;word-break:normal}
table.ck small{display:block;color:var(--mut)}
.pass{color:var(--ac);font-weight:700}
.fail{color:var(--er);font-weight:700}`;
document.head.append(css);

// ---------- EGM2008 geoid grid (embedded) ----------
let G8;
function grid08(){if(G8===undefined){const e=g('n08');G8=e?JSON.parse(e.textContent):null}return G8}
function n08(lat,lon){
  const G=grid08();if(!G)return NaN;
  const x=(lon-G.x0)/G.d,y=(lat-G.y0)/G.d;
  if(!(x>=0&&y>=0&&x<=G.nx-1&&y<=G.ny-1))return NaN;
  const i=Math.min(Math.floor(x),G.nx-2),j=Math.min(Math.floor(y),G.ny-2),u=x-i,v=y-j,z=(a,b)=>G.v[b*G.nx+a];
  return z(i,j)*(1-u)*(1-v)+z(i+1,j)*u*(1-v)+z(i,j+1)*(1-u)*v+z(i+1,j+1)*u*v;
}

// ---------- Rounding of displayed values ----------
const fix=(s,d)=>s.replace(/^-?\d+(\.\d+)?/,n=>(+n).toFixed(d));
function round(k,v){
  if(/^Geoid height N \(EGM/.test(k))return fix(v,2);
  if(/^Ellipsoidal/.test(k))return fix(v,1);
  const id=k.split('\n').pop();
  if(/^Orthometric/.test(k))return fix(v,1)+(v==='N/A'?'':' (DSM global LE90 about 2 m)');
  if(k==='Height statistics')return v.replace(/-?\d+\.\d+/g,n=>(+n).toFixed(0));
  if(k==='Slope')return fix(v,1);
  if(/^Aspect/.test(k))return fix(v,0);
  if(/curvature/.test(k))return v==='N/A'?v:(+v.split(' ')[0]).toExponential(1)+' 1/m';
  if(k==='Terrain correction'||/^gravi/.test(id)||id==='second_r_derivative')return fix(v,1);
  if(/^(geoid|height_anomaly)/.test(id))return fix(v,2);
  if(id==='potential_ell'||id==='water_column')return fix(v,0);
  return v;
}

// ---------- Ellipsoidal height h = H + N, added to the report ----------
const end=n=>k=>k.endsWith('\n'+n);
function prep(S){
  const c=S.ctx||{lat:+g('la').value,lon:+g('lo').value};
  const rows=S.flatMap(s=>s[1]);
  const H=rows.find(r=>/^Orthometric/.test(r[0])),N=rows.find(r=>end('geoid')(r[0]));
  const M=n08(c.lat,c.lon),useM=!isNaN(M);
  if(!(H&&(useM||N)))return;
  const n=useM?M:parseFloat(N[1]),h=parseFloat(H[1])+n,dsm=S[0][1];
  const note=useM?'h = H + N, both referred to EGM2008.':'h = H + N (XGM2019e); point is outside the EGM2008 grid, so this is approximate.';
  const add=[['Ellipsoidal height h (WGS84)',(isNaN(h)?'N/A':h.toFixed(2)+' m')+'\n'+note]];
  if(useM)add.push(['Geoid height N (EGM2008)',M.toFixed(3)+' m\ndegree 2190, bilinear interpolation']);
  if(useM){const ref=S.find(x=>/^METHODS/.test(x[0]));if(ref)ref[1].push(
    ['Ellipsoidal height','h = H + N. H is the Copernicus DEM height (EGM2008); N is bilinearly interpolated from an EGM2008 geoid grid (ICGEM; degree 2190, grid step 0.01°, tide-free, zero-degree term included, WGS84).'],
    ['Geoid model','Pavlis et al. (2012). J. Geophys. Res. Solid Earth 117, B04406.']);}
  dsm.splice(dsm.findIndex(r=>r[0]===H[0])+1,0,...add);
}

// ---------- Summary cards ----------
const KP=[
  ['Height H',k=>/^Orthometric/.test(k),'EGM2008; global LE90 about 2 m'],
  ['Ellipsoidal height h',k=>/^Ellipsoidal/.test(k),'WGS84; h = H + N'],
  ['Geoid N (EGM2008)',k=>/^Geoid height N \(EGM2008\)/.test(k),'DEM vertical datum'],
  ['Slope',k=>k==='Slope','Copernicus GLO-30'],
  ['Terrain correction',k=>k==='Terrain correction','tesseroid, 2670 kg/m³'],
  ['Simple Bouguer',end('gravity_anomaly_bg'),'XGM2019e grid'],
  ['Complete spherical Bouguer',end('gravity_anomaly_csb'),'model: REQ_TOPO_2015'],
  ['Isostatic anomaly',end('gravity_anomaly_iso'),'model: RWI_TOIS_2012']
];
// returns [label, displayed text, note, unrounded first line]
function kpis(S){
  const rows=S.flatMap(s=>s[1]),out=[];
  for(const [label,test,note] of KP){
    const r=rows.find(r=>test(r[0]));if(!r)continue;
    const raw=r[1].split('\n')[0];
    const t=round(r[0],raw).replace(/ \(.*\)$/,'');
    out.push([label,/^N\/A/.test(t)?'N/A':t,note,raw.replace(/ \(.*\)$/,'')]);
  }
  return out;
}

// ---------- Terrain derivatives at the point ----------
// The core deriv() evaluates one 3×3 window at the node south-west of the point. Here the gradient
// and second derivatives are evaluated at the four nodes around the point (same formulas as the core)
// and interpolated bilinearly to the point. Within one cell of the DEM edge the four windows are
// incomplete, so the core's single clamped window is used instead (see the 'edge' warning).
const deriv0=deriv;
function nodeD(D,i,j){
  const{lats:A,Z,nc}=D,z=[0,1,2].map(a=>[0,1,2].map(b=>Z[(i-1+a)*nc+j-1+b]));
  const W=Math.sqrt(1-0.00669437999014*Math.sin(rad(A[i]))**2),dy=D.cs*Math.PI/180*6378137*(1-0.00669437999014)/(W*W*W),dx=D.cs*Math.PI/180*6378137/W*Math.cos(rad(A[i]));
  const gx=((z[0][2]+2*z[1][2]+z[2][2])-(z[0][0]+2*z[1][0]+z[2][0]))/(8*dx),gy=((z[2][0]+2*z[2][1]+z[2][2])-(z[0][0]+2*z[0][1]+z[0][2]))/(8*dy);
  const r=(z[1][2]-2*z[1][1]+z[1][0])/dx**2,t=(z[2][1]-2*z[1][1]+z[0][1])/dy**2,s=(z[2][2]-z[2][0]-z[0][2]+z[0][0])/(4*dx*dy),p=(z[1][2]-z[1][0])/(2*dx),q=(z[2][1]-z[0][1])/(2*dy);
  return[gx,gy,p,q,r,t,s];
}
deriv=function(D,lat,lon){
  const{lats:A,lons:B}=D,i=ss(A,lat)-1,j=ss(B,lon)-1;
  if(i<1||j<1||i>A.length-3||j>B.length-3)return deriv0(D,lat,lon);
  const wl=(lat-A[i])/(A[i+1]-A[i]),wo=(lon-B[j])/(B[j+1]-B[j]),w=[(1-wl)*(1-wo),(1-wl)*wo,wl*(1-wo),wl*wo];
  const n=[[i,j],[i,j+1],[i+1,j],[i+1,j+1]].map(([a,b])=>nodeD(D,a,b));
  const [gx,gy,p,q,r,t,s]=n[0].map((_,k)=>n.reduce((u,x,m)=>u+w[m]*x[k],0));
  const dn=(p*p+q*q)*Math.sqrt(1+p*p+q*q),z0=Math.abs(dn)<1e-12;
  return{slope:deg(Math.atan2(Math.hypot(gx,gy),1)),asp:(deg(Math.atan2(-gx,-gy))+360)%360,prof:z0?0:-(p*p*r+2*p*q*s+q*q*t)/dn,plan:z0?0:-(p*p*t-2*p*q*s+q*q*r)/dn};
};

// ---------- Coverage warnings ----------
// DEM geometry from the Arc ASCII header (same convention as parseAsc: cell-centre nodes).
function geo(txt){
  const h={};
  for(const l of String(txt).slice(0,2000).split('\n').slice(0,6)){const p=l.trim().split(/\s+/);if(p.length>1)h[p[0].toLowerCase()]=+p[1]}
  if(!['ncols','nrows','xllcorner','yllcorner','cellsize'].every(k=>isFinite(h[k])))return null;
  const cs=h.cellsize;
  return{cs,nr:h.nrows,nc:h.ncols,lonMin:h.xllcorner+cs/2,lonMax:h.xllcorner+(h.ncols-.5)*cs,latMin:h.yllcorner+cs/2,latMax:h.yllcorner+(h.nrows-.5)*cs};
}
const f4=v=>v.toFixed(4);
// bil() returns NaN unless the point lies strictly between cell-centre nodes
const inside=(lat,lon,m)=>lat>m.latMin&&lat<m.latMax&&lon>m.lonMin&&lon<m.lonMax;
function demWarn(c,m){
  const W=[],{lat,lon,rd}=c;
  if(!inside(lat,lon,m)){
    W.push({id:'out',t:`The point is outside the DEM area where heights can be interpolated (Lat ${f4(m.latMin)}° to ${f4(m.latMax)}°, Lon ${f4(m.lonMin)}° to ${f4(m.lonMax)}°, cell centres). DEM values and h are N/A.`});
    return W;
  }
  // same condition as the fallback in deriv() above
  const ti=(lat-m.latMin)/m.cs,tj=(lon-m.lonMin)/m.cs;
  if(ti<=1||tj<=1||m.nr-1-ti<1||m.nc-1-tj<1)
    W.push({id:'edge',t:'The point is within one cell of the DEM edge, so slope, aspect and curvature come from a single 3×3 window next to the point and are not interpolated to it.'});
  if(!(rd>=2*m.cs)){
    W.push({id:'small',t:`The TC window (±${rd}°) is smaller than two DEM cells (${(2*m.cs*3600).toFixed(1)}″), so the terrain correction is not meaningful.`});
  }else{
    const la0=lat-rd,la1=lat+rd,lo0=lon-rd,lo1=lon+rd,sides=[];
    if(la0<m.latMin)sides.push('south');
    if(la1>m.latMax)sides.push('north');
    if(lo0<m.lonMin)sides.push('west');
    if(lo1>m.lonMax)sides.push('east');
    if(sides.length){
      const a=Math.max(0,Math.min(la1,m.latMax)-Math.max(la0,m.latMin)),b=Math.max(0,Math.min(lo1,m.lonMax)-Math.max(lo0,m.lonMin)),miss=1-a*b/(4*rd*rd);
      W.push({id:'trunc',t:`The TC window (±${rd}°) extends beyond the DEM on the ${sides.join(', ')} side${sides.length>1?'s':''}. About ${miss<0.001?'<0.1':(miss*100).toFixed(1)}% of the window area (measured in degrees) is missing, so the terrain correction uses only the part inside the DEM.`});
    }
  }
  return W;
}
function warnings(S){
  const c=S.ctx;if(!c)return null;
  const W=c.gm?demWarn(c,c.gm):[{id:'geo',t:'The DEM header could not be read, so the DEM coverage checks were skipped.'}];
  const G=grid08();
  if(G&&!W.some(w=>w.id==='out')&&isNaN(n08(c.lat,c.lon)))
    W.push({id:'egm',t:`The point is outside the embedded EGM2008 geoid grid (Lat ${G.y0} to ${+(G.y0+(G.ny-1)*G.d).toFixed(4)}°, Lon ${G.x0} to ${+(G.x0+(G.nx-1)*G.d).toFixed(4)}°). h uses the XGM2019e geoid N instead and is approximate.`});
  const x=S.find(s=>/^XGM2019e/.test(s[0]));
  if(x){
    const R=x[1].filter(r=>r[0].includes('\n')),bad=R.filter(r=>r[1].split('\n')[0].startsWith('N/A')).map(r=>r[0].split('\n').pop());
    if(bad.length===R.length&&R.length)W.push({id:'xgm',t:`None of the ${R.length} ICGEM grids returns a value at this point: it is outside the grid area or next to nodes without data.`});
    else if(bad.length)W.push({id:'xgm',t:`${bad.length} of ${R.length} ICGEM grids return no value at this point (${bad.slice(0,4).join(', ')}${bad.length>4?', and '+(bad.length-4)+' more':''}): it is outside the grid area or next to nodes without data. Those rows show N/A.`});
  }
  return W;
}
function warnBox(S){
  const W=warnings(S);if(!W)return null;
  if(!W.length)return el('div','Coverage checks passed: the point and the TC window lie inside the DEM, and the EGM2008 and XGM2019e grids return values at the point.','wn ok');
  const d=el('div',undefined,'wn');d.append(el('b','Warnings'));
  W.forEach(w=>d.append(el('p',w.t)));
  return d;
}

// ---------- Data in use ----------
// ICGEM header (text before end_of_head) as {key: value}
function head(t){
  const k=t.indexOf('end_of_head'),h={};
  for(const l of t.slice(0,k<0?2000:k).split('\n')){const m=l.match(/^\s*(\w+)\s+(.*)$/);if(m&&!(m[1] in h))h[m[1]]=m[2].trim()}
  return h;
}
const num=v=>{const x=+v;return isFinite(x)?String(+x.toFixed(6)):String(v)};
const u=a=>[...new Set(a.filter(x=>x!==undefined))];
const dens=v=>String(v).replace(/\*\*3/g,'³');
function dataPanel(S){
  const c=S.ctx;if(!c)return null;
  const R=[],dsm=S[0][1],val=n=>{const r=dsm.find(x=>x[0]===n);return r?r[1]:null},lines=a=>a.filter(Boolean).join('\n');
  const kmN=c.rd*Math.PI/180*6371,kmE=kmN*Math.cos(c.lat*Math.PI/180);
  R.push(['Point and TC window',lines([`Lat ${c.lat}°, Lon ${c.lon}°`,`square window ±${c.rd}° in latitude and longitude (about ±${kmN.toFixed(1)} km N–S, ±${kmE.toFixed(1)} km E–W)`])]);
  R.push(['Source of the data',`DEM: ${c.src.dem}\nICGEM grids: ${c.src.xgm}`]);
  R.push(['DEM',lines(['Copernicus DEM GLO-30, a digital surface model',val('File'),val('Grid'),'Vertical datum EGM2008; heights are interpolated bilinearly between cell centres'])]);
  R.push(['DEM extent',val('Cell-centre extent')||'N/A']);
  R.push(['DEM accuracy','Only global figures are available (LE90 values under ACCURACY AND LIMITATIONS). They are not an error estimate for this point.']);
  R.push(['Terrain correction input',`Computed from this DEM only: window as above, ρ = ${RC} kg/m³. Nothing outside the window or beyond the DEM edge is included.`]);
  const hs=c.hd?[...c.hd.values()]:[];
  if(hs.length){
    const geom=h=>`step ${num(h.gridstep)}°, Lat ${num(h.latlimit_south)}° to ${num(h.latlimit_north)}°, Lon ${num(h.longlimit_west)}° to ${num(h.longlimit_east)}° (${h.latitude_parallels} × ${h.longitude_parallels} nodes)`;
    const gs=u(hs.map(geom)),dt=u(hs.map(h=>h.generating_date)).sort();
    R.push(['ICGEM grids',lines([`${hs.length} grids; generating institute: ${u(hs.map(h=>h.generating_institute)).join(', ')}`,dt.length?`generated ${dt[0]}${dt.length>1?' to '+dt[dt.length-1]:''}`:'',(gs.length>1?'grid geometry differs between grids:\n':'')+gs.join('\n'),'bilinear interpolation to the point'])]);
    const by=new Map();for(const h of hs){if(!by.has(h.modelname))by.set(h.modelname,[]);by.get(h.modelname).push(h)}
    for(const [mn,L] of by){
      const fn=h=>h.functional.split(/\s+/)[0],f=L.map(fn);
      const dl=(key,label)=>{const m=new Map();for(const h of L)if(h[key]!==undefined){const k=dens(h[key]);if(!m.has(k))m.set(k,[]);m.get(k).push(fn(h))}return[...m].map(([v,a])=>`${label} ${v} (${a.join(', ')})`)};
      const dd=[...dl('crust_density','crust density'),...dl('water_density','water density')];
      const red=f.some(x=>/^gravity_anomaly_(csb|iso)$/.test(x));
      R.push([mn,lines([`${L.length} grid${L.length>1?'s':''}${L.length<=3?': '+f.join(', '):''}`,
        `degree ${u(L.map(h=>h.max_used_degree)).join(', ')}; ${u(L.map(h=>h.tide_system)).join(', ')}; reference system ${u(L.map(h=>h.refsysname)).join(', ')}`,
        dd.length?'densities in the headers: '+dd.join('; '):'no density stated in the headers',
        red?'Gravity anomaly grid. The ICGEM header names only the reduction model, so it is not a topography-only quantity.':''])]);
    }
  }
  const G=grid08();
  R.push(['Geoid N (for h)',G?`EGM2008 geoid grid embedded in this file: step ${G.d}°, Lat ${+G.y0.toFixed(4)}° to ${+(G.y0+(G.ny-1)*G.d).toFixed(4)}°, Lon ${+G.x0.toFixed(4)}° to ${+(G.x0+(G.nx-1)*G.d).toFixed(4)}° (${G.ny} × ${G.nx} nodes); bilinear interpolation. Used only for h = H + N.`:'No EGM2008 grid in this file.']);
  R.push(['Other data','None. The report uses only the DEM, the ICGEM grids above and the EGM2008 geoid grid.']);
  return['DATA IN USE',R];
}

// ---------- Hooks into the app ----------
// compute(): remember the point, window and DEM geometry for show() and the self-check.
let inCheck=false;
const compute0=compute;
compute=function(demTxt,xtx,LAT,LON,rd,demName){
  const r=compute0(demTxt,xtx,LAT,LON,rd,demName);
  const gm=geo(demTxt);
  const mr=r.S.find(x=>/^METHODS/.test(x[0])),mrow=mr&&mr[1].find(x=>x[0]==='Methods');
  if(mrow)mrow[1]=mrow[1].replace('Curvature: second-order finite differences.','Curvature: second-order finite differences. Gradient and second derivatives are computed at the four nodes around the point and interpolated bilinearly to it; within one cell of the DEM edge a single window is used.');
  const fl=id=>{const e=g(id);return !inCheck&&e&&e.files&&e.files.length};
  const hd=new Map();
  for(const t of Object.values(xtx)){const h=head(t),n=(h.functional||'').split(/\s+/)[0];if(n&&h.modelname&&!hd.has(n))hd.set(n,h)}
  r.S.ctx={lat:LAT,lon:LON,rd:rd,gm:gm,hd:hd,src:{dem:fl('fd')?'selected file':'embedded in this file',xgm:fl('fx')?'selected files':'embedded in this file'}};
  // deriv() clamps its 3×3 window to the DEM edge, so outside the DEM it still returns numbers; they are meaningless
  if(gm&&!inside(LAT,LON,gm))for(const row of r.S[0][1])if(/^(Slope|Aspect|Profile curvature|Plan curvature)/.test(row[0]))row[1]='N/A';
  return r;
};
show=function(S){
  const o=g('out');o.innerHTML='';
  prep(S);
  const dp=dataPanel(S);
  if(dp){const k=S.findIndex(x=>/^ACCURACY/.test(x[0]));S.splice(k<0?S.length:k,0,dp)}
  const wb=warnBox(S);if(wb)o.append(wb);
  const kp=el('div',undefined,'kp');
  for(const [label,v,note] of kpis(S)){const c=el('div');c.append(el('span',label),el('b',v),el('small',note));kp.append(c)}
  o.append(kp);
  for(const [title,list] of S){
    const d=el('details',undefined,'card'),tb=el('table');
    d.append(el('summary',title),tb);
    for(const [k,v] of list){
      const tr=tb.insertRow();tr.insertCell().textContent=k;
      const td=tr.insertCell(),lines=v.split('\n');
      if(!/^(ACCURACY|METHODS|DATA IN USE)/.test(title)){td.title=v;lines[0]=round(k,lines[0]);}
      td.textContent=lines.join('\n');td.style.whiteSpace='pre-wrap';
    }
    o.append(d);
  }
};

// ---------- Self-check (regression test) ----------
async function runCheck(btn,out){
  btn.disabled=true;out.textContent='Running…';
  try{
    await new Promise(r=>setTimeout(r,30));
    const E=await loadEmbedded();
    if(!E)throw Error('this file has no embedded data');
    const rows=[]; // [label, expected, shown, raw, ok]
    inCheck=true;let S;
    try{S=compute(E.dem,E.xt,REF.lat,REF.lon,REF.rd,E.dn).S}finally{inCheck=false}
    prep(S);
    const K=new Map(kpis(S).map(k=>[k[0],k]));
    for(const [l,e] of REF.exp){const k=K.get(l),s=k?k[1]:'missing';rows.push([l,e,s,k?k[3]:'',s===e])}
    const ng=Object.keys(E.xt).length;
    rows.push(['Data in use',`${REF.dem}; ${REF.ngrids} grids`,`${E.dn}; ${ng} grids`,'',E.dn===REF.dem&&ng===REF.ngrids]);
    const hv=[...S.ctx.hd.values()],nm=new Set(hv.map(h=>h.modelname)).size,dp=dataPanel(S);
    rows.push(['ICGEM headers',`${REF.nmodels} models; ${REF.ngrids} grids`,`${nm} models; ${hv.length} grids`,'',nm===REF.nmodels&&hv.length===REF.ngrids&&!!dp&&dp[1].length>=10]);
    const W=warnings(S)||[];
    rows.push(['Warnings at this point','none',W.length?W.map(w=>w.id).join(', '):'none','',W.length===0]);
    // warning logic on the real DEM geometry
    const m=S.ctx.gm,T=[];
    if(m){
      const cs=m.cs,mid={lat:(m.latMin+m.latMax)/2,lon:(m.lonMin+m.lonMax)/2};
      T.push(['centre, window ±0.01°',{lat:mid.lat,lon:mid.lon,rd:.01},[]],
             ['first cell at south edge, window 2.5 cells',{lat:m.latMin+.5*cs,lon:mid.lon,rd:2.5*cs},['edge','trunc']],
             ['last cell at north edge, window 2.5 cells',{lat:m.latMax-.5*cs,lon:mid.lon,rd:2.5*cs},['edge','trunc']],
             ['2.5 cells from the edge, window 2.2 cells',{lat:m.latMin+2.5*cs,lon:mid.lon,rd:2.2*cs},[]],
             ['point east of the DEM',{lat:mid.lat,lon:m.lonMax+.01,rd:.01},['out']],
             ['window larger than the DEM',{lat:mid.lat,lon:mid.lon,rd:1},['trunc']],
             ['window of one cell',{lat:mid.lat,lon:mid.lon,rd:cs},['small']]);
    }
    const bad=T.filter(([n,c,e])=>JSON.stringify(demWarn(c,m).map(w=>w.id))!==JSON.stringify(e)).map(t=>t[0]);
    rows.push(['Warning logic',`${T.length} of ${T.length} cases`,`${T.length-bad.length} of ${T.length} cases`,bad.join('; '),T.length>0&&!bad.length]);
    const nf=rows.filter(r=>!r[4]).length;
    out.innerHTML='';
    const sm=el('p',nf?`${nf} of ${rows.length} checks FAILED.`:`All ${rows.length} checks passed.`,nf?'fail':'pass');
    const tb=el('table',undefined,'ck');
    const h=tb.insertRow();['Quantity','Expected','Shown',''].forEach(t=>{const c=h.insertCell();c.textContent=t;c.style.color='var(--mut)'});
    for(const [l,e,s,raw,ok] of rows){
      const tr=tb.insertRow();tr.insertCell().textContent=l;tr.insertCell().textContent=e;
      const c=tr.insertCell();c.append(document.createTextNode(s));if(raw)c.append(el('small',raw));
      const st=tr.insertCell();st.textContent=ok?'OK':'FAIL';st.className=ok?'pass':'fail';
    }
    const w=el('div');w.style.overflowX='auto';w.append(tb);
    out.append(sm,w,el('p',`Reference: Lat ${REF.lat}°, Lon ${REF.lon}°, TC window ±${REF.rd}°; values recorded from the app on 2026-12-13. The check does not change the inputs or the report.`,'s'));
  }catch(e){out.textContent='Error: '+e.message}
  btn.disabled=false;
}
const card=el('details',undefined,'card'),btn=el('button','Run check'),res=el('div');
card.append(el('summary','SELF-CHECK (REGRESSION TEST)'),
  el('p','Computes the reference point from the embedded data and compares the displayed values with those recorded earlier. Run it after every patch.','s'),btn,res);
btn.onclick=()=>runCheck(btn,res);
g('out').after(card);
})();
</script>"""


def geoid_block():
    dirs = [os.path.dirname(os.path.abspath(__file__)), "/storage/emulated/0/Download"]
    hits = [p for d in dirs for p in glob.glob(os.path.join(d, "geoid_EGM2008*.gdf"))]
    if not hits:
        return ""
    with open(max(hits, key=os.path.getmtime), encoding="utf-8", errors="replace") as f:
        head, body = f.read().split("end_of_head", 1)
    info = {p[0]: p[1] for p in (l.split() for l in head.splitlines()) if len(p) > 1}
    if info.get("modelname", "").lower() != "egm2008" or info.get("functional") != "geoid":
        sys.exit("The .gdf file is not an EGM2008 geoid grid.")
    pts = {}
    for p in (l.split() for l in body.splitlines()[1:]):
        if len(p) >= 3:
            pts[(round(float(p[1]), 5), round(float(p[0]), 5))] = float(p[2])
    ys = sorted({k[0] for k in pts})
    xs = sorted({k[1] for k in pts})
    if len(pts) != len(xs) * len(ys) or 999.0 in pts.values():
        sys.exit("The EGM2008 grid is incomplete.")
    g = {"x0": xs[0], "y0": ys[0], "d": float(info["gridstep"]), "nx": len(xs), "ny": len(ys),
         "v": [round(pts[(y, x)], 4) for y in ys for x in xs]}
    return '<script id="n08" type="application/json">' + json.dumps(g, separators=(",", ":")) + "</script>"


def find_file():
    if FILE:
        return FILE
    dirs = [os.path.dirname(os.path.abspath(__file__)), "/storage/emulated/0/Download"]
    hits = [p for d in dirs for p in glob.glob(os.path.join(d, "GeoDataManager*.html"))]
    if not hits:
        sys.exit("GeoDataManager*.html not found. Set FILE at the top of this script.")
    return max(hits, key=os.path.getmtime)


path = find_file()
with open(path, encoding="utf-8", newline="") as f:
    html = f.read()
if "function show(S)" not in html or "</body>" not in html:
    sys.exit("This is not the expected GeoDataManager file: " + path)

grid = geoid_block()
if not grid:  # keep the grid stored by an earlier run
    m = re.search(r'<script id="n08" type="application/json">[^<]*</script>', html)
    grid = m.group(0) if m else ""
if not grid:
    sys.exit("geoid_EGM2008.gdf not found. Put it next to this script or in Download.")

if BEGIN in html and END in html:  # replace an earlier patch
    a, b = html.index(BEGIN), html.index(END) + len(END)
    html = html[:a] + html[b:]
i = html.rindex("</body>")
html = html[:i] + BEGIN + grid + JS + END + html[i:]

if not os.path.exists(path + ".bak"):
    shutil.copy2(path, path + ".bak")
with open(path + ".tmp", "w", encoding="utf-8", newline="") as f:
    f.write(html)
os.replace(path + ".tmp", path)
print("Patched:", path)
print("Backup :", path + ".bak")
