// Paper airplanes: one for every order in the records (a lead starts a helper or sends one word), none made up.
// The server takes the orders from the records with `orders`; the page flies them. A test loads this without a page.
(function(){
var BLUE='#2f6fe0',YELLOW='#f5c518';          // the main lead, and the leads under it; everyone else wears their team's colour
var FLY=1500,REST=600,GAP=220,MOST=8,KEEP=600e3,STALE=60; // ms, ms, ms, planes at once, ms kept, seconds too old to fly
var DAY=24*3600e3,BIG=32<<20,UP=['main','team-lead','lead']; // a word to one of these goes up: a report, no order
/* ---------- the records (only ids, times, names and who to: no message text is kept) ---------- */
var logs=new Map(),notes=new Map(),folders=new Map(),mains=new Map();
function readLog(fs,file,s){
var c=logs.get(file);if(!c||s.size<c.pos)logs.set(file,c={pos:Math.max(0,s.size-BIG),calls:new Map(),starts:new Set(),at:s.mtimeMs});
c.at=s.mtimeMs;if(s.size===c.pos)return c;
var buf=Buffer.alloc(s.size-c.pos),fd;try{fd=fs.openSync(file,'r');fs.readSync(fd,buf,0,buf.length,c.pos)}catch(e){return c}finally{if(fd!==undefined)fs.closeSync(fd)}
var end=buf.lastIndexOf(10);if(end<0)return c;c.pos+=end+1; // a line still being written waits
buf.toString('utf8',0,end).split('\n').forEach(function(line){
if(line.indexOf('"tool_use"')<0&&line.indexOf('"is_error":true')<0)return;
var j;try{j=JSON.parse(line)}catch(e){return}
var blocks=j&&j.message&&j.message.content;if(!Array.isArray(blocks))return;
blocks.forEach(function(b){
if(j.type==='user'&&b&&b.type==='tool_result'&&b.is_error===true){c.calls.delete(b.tool_use_id);c.starts.delete(b.tool_use_id)}
if(j.type!=='assistant'||!b||b.type!=='tool_use')return;
var i=b.input||{},at=Date.parse(j.timestamp);
if(b.name==='Task'||b.name==='Agent'){c.starts.add(b.id);c.calls.set(b.id,{at:at,start:true,name:String(i.name||'')})}
else if(b.name==='SendMessage')c.calls.set(b.id,{at:at,to:String(i.to||i.recipient||'')})})});
return c}
function note(fs,file){var n=notes.get(file);if(n)return n;try{n=JSON.parse(fs.readFileSync(file,'utf8'))}catch(e){return null}notes.set(file,n);return n}
// dir: Claude Code's records of the project. -> orders of the last ten minutes, oldest first
function orders(o){
var fs=o.fs,path=o.path,dir=o.dir,now=o.now,out=[];
function list(d){try{return fs.readdirSync(d)}catch(e){return []}}
var names=new Set(list(dir)),sessions=new Set([...names].map(function(n){return n.replace(/\.jsonl$/,'')}));
function stat(f){try{return fs.statSync(f)}catch(e){return null}}
sessions.forEach(function(sess){
var sub=path.join(dir,sess,'subagents'),files=list(sub);
var runs=['' ].concat(files.filter(function(f){return /\.meta\.json$/.test(f)}).map(function(f){return f.slice(0,-10)}));
var read=[],stamp=o.stamps?o.stamps(sub,now,folders):stat;
runs.forEach(function(run){var file=run?path.join(sub,run+'.jsonl'):path.join(dir,sess+'.jsonl'),s;
if(run)s=stamp(file);else{if(!names.has(sess+'.jsonl'))return;s=mains.get(file);
// a main record long untouched is asked again only after a minute
if(!s||now-s.s.mtimeMs<=DAY||Math.abs(now-s.at)>=60e3){var got=stat(file);if(!got)return;mains.set(file,s={s:got,at:now})}s=s.s}
if(!s||now-s.mtimeMs>KEEP)return;var log=readLog(fs,file,s);if(log)read.push({run:run,log:log})});
if(!read.some(function(r){return [...r.log.calls.values()].some(function(c){return now-c.at<=KEEP})}))return;
var helpers=runs.slice(1).map(function(run){var n=note(fs,path.join(sub,run+'.meta.json'));return n&&typeof n.agentType==='string'?{run:run,agent:n.agentType.slice(0,130),name:n.name,call:n.toolUseId,by:null}:null}).filter(Boolean);
var named=new Map();
read.forEach(function(r){r.log.calls.forEach(function(c,id){if(!c.start)return;helpers.forEach(function(h){if(h.call===id){h.by=r.run;if(c.name)named.set(c.name,h)}})})});
read.forEach(function(r){
var me=r.run?helpers.find(function(h){return h.run===r.run}):null;if(r.run&&!me)return;
r.log.calls.forEach(function(c,id){
if(now-c.at>KEEP||!(now-c.at>=-KEEP))return;
var to;
if(c.start)to=helpers.find(function(h){return h.call===id});
else{if(UP.indexOf(c.to)>=0)return;
to=named.get(c.to)||helpers.find(function(h){return h.run===c.to||h.run==='agent-'+c.to})||helpers.filter(function(h){return h.agent===c.to||h.name===c.to}).pop()}
if(!to||to===me||(me&&me.by===to.run))return;
out.push({id:id,at:c.at,age:Math.max(0,Math.round((now-c.at)/1000)),from:me?{agent:me.agent,run:me.run}:null,to:{agent:to.agent,run:to.run},starts:r.log.starts.size>0})})})});
return out.sort(function(a,b){return a.at-b.at})}
/* ---------- which of them fly: never on first load, never twice ---------- */
function planner(){var seen=null;return {take:function(list,how){
var first=!seen;seen=seen||new Set();
var fresh=(list||[]).filter(function(o){if(seen.has(o.id))return false;seen.add(o.id);return true});
if(first||how.still||how.hidden)return [];
fresh=fresh.filter(function(o){return !(o.age>STALE)});
var out=fresh.slice(0,MOST).map(function(o,i){return Object.assign({},o,{delay:i*GAP,more:0})});
if(fresh.length>MOST)out[MOST-1].more=fresh.length-MOST;
return out}}}
/* ---------- the way and the plane ---------- */
// a light arc from a to b: [x, y, heading in degrees]
function at(a,b,t){var dx=b[0]-a[0],dy=b[1]-a[1],lift=Math.min(140,30+Math.hypot(dx,dy)*0.18),cx=a[0]+dx/2,cy=a[1]+dy/2-lift*2,u=1-t;
return [u*u*a[0]+2*u*t*cx+t*t*b[0],u*u*a[1]+2*u*t*cy+t*t*b[1],Math.atan2(u*(cy-a[1])+t*(b[1]-cy),u*(cx-a[0])+t*(b[0]-cx))*180/Math.PI]}
function n2(v){return Math.round(v*100)/100}
function place(x,y,deg,k){return 'translate('+n2(x)+','+n2(y)+') rotate('+n2(deg)+') scale('+n2(k)+')'}
function shade(c,k){k=k||0.74;return '#'+[1,3,5].map(function(i){return ('0'+Math.round(parseInt(c.slice(i,i+2),16)*k).toString(16)).slice(-2)}).join('')}
// folded paper seen from above, nose to the right: a thin light edge, two wings in two tones, the fold darker
function shape(c){function p(pts,more){return '<polygon points="'+pts+'" '+more+' stroke-linejoin="round"/>'}
return p('19,0 -17,-13 -10,-3 -13,0 -10,3 -17,13','fill="none" stroke="#fffdf8" stroke-width="3.4"')
+p('19,0 -17,-13 -10,-3','fill="'+c+'"')+p('19,0 -10,3 -17,13','fill="'+shade(c)+'"')+p('19,0 -10,-3 -13,0 -10,3','fill="'+shade(c,0.52)+'"')}
globalThis.OfficePlanes={BLUE:BLUE,YELLOW:YELLOW,FLY:FLY,orders:orders,planner:planner,at:at,place:place,shade:shade,shape:shape};
if(typeof document==='undefined')return;

/* ---------- the page ---------- */
var NS='http://www.w3.org/2000/svg',still=matchMedia('(prefers-reduced-motion: reduce)'),plan=planner(),air=[],frame=0;
function el(cls){var e=document.createElementNS(NS,'g');e.setAttribute('class',cls);return e}
// where someone sits, in the floor's own units
function desk(who){var s=document.getElementById('scene');if(!s)return null;
var all=[].slice.call(s.querySelectorAll('g.who[data-who]')),key=who?who.agent:':main';
var g=(who&&all.find(function(e){return e.getAttribute('data-who')===key+'#'+who.run}))||all.find(function(e){return e.getAttribute('data-who')===key})||all.find(function(e){return e.getAttribute('data-who').indexOf(key+'#')===0});
if(!g)return null;var c=g.querySelector('ellipse'),plate=g.closest('.plate'),m=plate&&/translate\(\s*([-\d.]+)[ ,]+([-\d.]+)/.exec(plate.getAttribute('transform')||'');
return [+c.getAttribute('cx')+(m?+m[1]:0),+c.getAttribute('cy')+(m?+m[2]:0)]}
function drop(p){if(p.el)p.el.remove()}
function clear(){air.forEach(drop);air=[];if(frame)cancelAnimationFrame(frame);frame=0}
function step(now){frame=0;if(still.matches||document.hidden)return clear();
var s=document.getElementById('scene'),world=s&&s.querySelector('#world'),m=s&&s.getScreenCTM();
air=air.filter(function(p){var t=(now-p.t0)/FLY;if(t<0)return true;
if(t>1+REST/FLY||!world||!m){drop(p);return false}
var a=desk(p.f.from)||[0,0],b=desk(p.f.to);if(!b){drop(p);return false}
a=[a[0],a[1]-45];b=[b[0],b[1]-24];
// never smaller on the screen than can be made out
var k=Math.max(1.4,32/(36*(m.a||1))),q=at(a,b,Math.min(1,t));
if(!p.el){p.el=el('plane');p.el.setAttribute('pointer-events','none');p.el.setAttribute('data-to',p.f.to.agent);p.dart=el('dart');p.dart.innerHTML=shape(p.f.colour);p.el.appendChild(p.dart);
if(p.f.more){p.num=el('more');p.num.innerHTML='<circle r="9" fill="#fffdf8" stroke="#1E1B16" stroke-width="1"/><text y="3.5" text-anchor="middle" font-size="10" font-weight="700" fill="#1E1B16">+'+p.f.more+'</text>';p.el.appendChild(p.num)}}
p.dart.setAttribute('transform',place(q[0],q[1],q[2],k));
if(p.num)p.num.setAttribute('transform',place(q[0]+12*k,q[1]-14*k,0,k));
if(p.el.parentNode!==world)world.appendChild(p.el);
return true});
if(air.length)frame=requestAnimationFrame(step)}
function take(list){var now=performance.now();
plan.take(list,{hidden:document.hidden}).forEach(function(f){if(!still.matches)air.push({f:f,t0:now+f.delay})});
if(air.length&&!frame)frame=requestAnimationFrame(step)}
document.addEventListener('visibilitychange',function(){if(document.hidden)clear()});
if(still.addEventListener)still.addEventListener('change',function(){if(still.matches)clear()});
globalThis.OfficePlanes.take=take;
})();
