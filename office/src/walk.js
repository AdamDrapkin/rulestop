// People at their desks and walking the corridors. Loaded by the page; a test loads it without a page.
// Desk life is a small pose change on one slow timer. A walk starts only when the drawn records change.
(function(){
var CELL=0.25,TICK=250,SPEED=1.5,MOST=6;
/* ---------- the way: a grid over the floor, what stands there taken out ---------- */
var grids=typeof WeakMap==='function'?new WeakMap():null;
function grid(part){var G=grids.get(part);if(G)return G;
var x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;part.f.forEach(function(r){x0=Math.min(x0,r[0]);y0=Math.min(y0,r[1]);x1=Math.max(x1,r[2]);y1=Math.max(y1,r[3])});
if(part.h){x0=Math.min(x0,-part.h);y0=Math.min(y0,-part.h);x1=Math.max(x1,part.h);y1=Math.max(y1,part.h)}
x0=Math.floor(x0/CELL)*CELL;y0=Math.floor(y0/CELL)*CELL;
var w=Math.ceil((x1-x0)/CELL)+1,h=Math.ceil((y1-y0)/CELL)+1,c=new Uint8Array(w*h);
function paint(r,grow,v){var i0=Math.max(0,Math.ceil((r[0]-grow-x0)/CELL-1e-6)),i1=Math.min(w-1,Math.floor((r[2]+grow-x0)/CELL+1e-6)),j0=Math.max(0,Math.ceil((r[1]-grow-y0)/CELL-1e-6)),j1=Math.min(h-1,Math.floor((r[3]+grow-y0)/CELL+1e-6));
for(var j=j0;j<=j1;j++)for(var i=i0;i<=i1;i++)c[j*w+i]=v}
// the higher the number the less one likes to go there; the corridors are painted last
part.f.slice().sort(function(a,b){return b[4]-a[4]}).forEach(function(r){paint(r,0,r[4])});
if(part.h)for(var j=0;j<h;j++)for(var i=0;i<w;i++)if(Math.hypot(x0+i*CELL,y0+j*CELL)<=part.h-0.05)c[j*w+i]=2;
part.b.forEach(function(r){paint(r,0.08,0)});
// the side of a stair: everything nearer its middle line than half its width, but not past its foot
(part.k||[]).forEach(function(k){for(var j=0;j<h;j++)for(var i=0;i<w;i++)if(beside(k,x0+i*CELL,y0+j*CELL))c[j*w+i]=0});
G={x0:x0,y0:y0,w:w,h:h,c:c};grids.set(part,G);return G}
function beside(k,x,y){var half=k[0],n=k[1].length;for(var i=1;i<n;i++){var a=k[1][i-1],b=k[1][i],dx=b[0]-a[0],dy=b[1]-a[1],t=((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy||1);
if(i===n-1&&t>1)continue;t=Math.max(0,Math.min(1,t));if(Math.hypot(x-a[0]-dx*t,y-a[1]-dy*t)<half)return true}return false}
function cell(G,p){var ci=Math.round((p[0]-G.x0)/CELL),cj=Math.round((p[1]-G.y0)/CELL),best=-1,bd=1e9;
for(var R=0;R<=8&&best<0;R++)for(var dj=-R;dj<=R;dj++)for(var di=-R;di<=R;di++){var i=ci+di,j=cj+dj;if(i<0||j<0||i>=G.w||j>=G.h||!G.c[j*G.w+i])continue;var d=Math.hypot(G.x0+i*CELL-p[0],G.y0+j*CELL-p[1]);if(d<bd){bd=d;best=j*G.w+i}}
return best}
var STEPS=[[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]],PRICE=[0,1.2,1,1.5,2.5];
function flat(part,a,b,lv){var G=grid(part),s=cell(G,a),t=cell(G,b);if(s<0||t<0)return null;
var w=G.w,n=w*G.h,cost=new Float32Array(n).fill(Infinity),from=new Int32Array(n).fill(-1),done=new Uint8Array(n),heap=[],tx=t%w,ty=(t/w)|0;
function push(f,v){var i=heap.length;heap.push([f,v]);while(i){var p=(i-1)>>1;if(heap[p][0]<=f)break;heap[i]=heap[p];i=p}heap[i]=[f,v]}
function pop(){var top=heap[0],last=heap.pop(),L=heap.length;if(L){var i=0;for(;;){var k=2*i+1;if(k>=L)break;if(k+1<L&&heap[k+1][0]<heap[k][0])k++;if(heap[k][0]>=last[0])break;heap[i]=heap[k];i=k}heap[i]=last}return top[1]}
cost[s]=0;push(0,s);
while(heap.length){var v=pop();if(v===t)break;if(done[v])continue;done[v]=1;var x=v%w,y=(v/w)|0;
for(var k=0;k<8;k++){var dx=STEPS[k][0],dy=STEPS[k][1],nx=x+dx,ny=y+dy;if(nx<0||ny<0||nx>=w||ny>=G.h)continue;var u=ny*w+nx;if(!G.c[u]||done[u])continue;
if(dx&&dy&&(!G.c[y*w+nx]||!G.c[ny*w+x]))continue;
var c=cost[v]+(dx&&dy?1.414:1)*PRICE[G.c[u]];if(c<cost[u]){cost[u]=c;from[u]=v;var ax=Math.abs(nx-tx),ay=Math.abs(ny-ty);push(c+Math.max(ax,ay)+.414*Math.min(ax,ay),u)}}}
if(s!==t&&from[t]<0)return null;
var out=[];for(var q=t;q>=0;q=from[q]){var p=[G.x0+(q%w)*CELL,G.y0+((q/w)|0)*CELL,lv?36:0,lv];
var L=out.length;if(L>1){var m=out[L-1],o=out[L-2];if(Math.abs((m[0]-o[0])*(p[1]-o[1])-(m[1]-o[1])*(p[0]-o[0]))<1e-6)out.pop()}out.push(p);if(q===s)break}
return out.reverse()}
function length(p){for(var i=1,n=0;i<p.length;i++)n+=Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]);return n}
// from a desk or the front desk to another: [x, y, height, level]; level -1 is on the stairs
function route(map,a,b){var la=a[2]||0,lb=b[2]||0;
if(la===lb)return flat(la?map.u[la-1]:map.g,a,b,la);
if(!la){var back=route(map,b,a);return back&&back.reverse()}
var up=map.u[la-1],best=null;
up.st.forEach(function(s){var first=flat(up,a,s.in,la),rest=route(map,[s.out[0],s.out[1],0],b);if(!first||!rest)return;
var all=first.concat(s.line.map(function(p){return [p[0],p[1],p[2],-1]}),rest);if(!best||length(all)<length(best))best=all});
return best}
/* ---------- who walks: only what the drawn records say happened ---------- */
function events(was,now){var out=[],main=':main';
function helper(k){return k!==main&&k.slice(0,6)!=='@tool:'}
Object.keys(now).forEach(function(k){var a=was[k],b=now[k];
// a second lead has no figure of its own to get up: the one figure changes desks and nobody walks
if(b.lead)return;
if(b.sign==='need'&&!(a&&a.sign==='need')){out.push({who:k,to:'front'});return}
// a lead sends its orders from its desk: nobody walks for a helper that starts
if(!helper(k)||!now[main])return;
if(a&&a.state==='working'&&(b.state==='done'||(b.state==='idle'&&(b.sign==='done'||b.sign==='error'||b.sign==='stopped'))))out.push({who:k,to:main})});
Object.keys(was).forEach(function(k){if(!now[k]&&!was[k].lead&&helper(k)&&now[main]&&was[k].state==='working')out.push({who:k,to:main})});
return out}
/* ---------- desk life ---------- */
function hash(s){for(var i=0,h=2166136261;i<s.length;i++)h=Math.imul(h^s.charCodeAt(i),16777619);return h>>>0}
// a: left hand up, b: right hand up (typing); rest; lean back; drink
function pose(key,t){var h=hash(key),n=96+h%64,p=(t+(h>>>8))%n;
if(p>=n-14&&p<n-4)return (h&1)?'drink':(Math.floor((t+(h>>>8))/n)&1)?'drink':'lean';
if(p>=n-34&&p<n-22)return 'lean';
return p<n*0.5&&p%12<9?(p%4<2?'a':'b'):'rest'}
// every step paints the whole floor again, so past sixty people typing the steps come half as often; with nobody it only looks for sleep
function pace(typing){return !typing?5000:typing>60?TICK*2:TICK}
// everyone who finishes gets up at once, however many; other errands wait while the floor is busy
function admits(walking,e){return e.to===':main'||walking<MOST}
// the way a walk takes on the floor as it is drawn now: from the walker's desk (or, when that has gone, from where it was,
// if that is still inside its room) to where it goes. null: there is no such walk any more.
function onward(map,w){var f=w.from,from=map.s[w.who]||(f&&map.r.some(function(r){return r[0]===f[3]&&r[4]===f[2]&&Math.abs(f[0]-r[1])<=r[3]/2&&Math.abs(f[1]-r[2])<=r[3]/2})?f:null),to=w.to==='front'?map.front:map.s[w.to];
if(!from||!to)return null;var p=route(map,from,to);return p&&p.length>1?p:null}
globalThis.OfficeWalk={onward:onward,admits:admits,route:route,events:events,pose:pose,grid:grid,pace:pace};
if(typeof document==='undefined')return;

/* ---------- the page ---------- */
var F=document.getElementById('floor');if(!F)return;
var still=matchMedia('(prefers-reduced-motion: reduce)'),NS='http://www.w3.org/2000/svg';
var map=null,was=null,drawn='',looks={},walkers={},timer=0,every=0,frame=0,tick=0,alive=0,quietUntil=0,desks=[];
function off(){return document.hidden||still.matches}
function scene(){return document.getElementById('scene')}
function set(e,n,v){v=String(v);if(e.getAttribute(n)!==v)e.setAttribute(n,v)}
function read(){var now={};desks=[];var s=scene();if(!s)return now;
s.querySelectorAll('.agent[data-agent-id]').forEach(function(e){var k=e.getAttribute('data-agent-id');if(/-empty$/.test(k))return;
var sc=e.querySelector('[data-screen]'),a={lead:e.hasAttribute('data-lead'),state:e.getAttribute('data-state'),sign:sc?sc.getAttribute('data-screen'):'',unsure:!!e.querySelector('.unsure')};now[k]=a;
var ppl=e.querySelector('.ppl'),arms=e.querySelector('.arms');
if(ppl){var t=ppl.querySelector('.torso'),h=ppl.querySelector('.hd');if(t&&h)looks[k]={torso:t.innerHTML,head:h.innerHTML,shirt:(ppl.getAttribute('data-cloth')||'').slice(-7),skin:ppl.getAttribute('data-skin')}}
if(ppl&&arms)desks.push({key:k,el:e,ppl:ppl,arms:arms,types:a.state==='working'&&!a.unsure&&(!a.sign||a.sign==='done'),pose:'rest'})});
s.querySelectorAll('.tower[data-inside]').forEach(function(e){var id=e.getAttribute('data-tower'),b=map&&(map.t||[]).find(function(t){return t[0]===id}),inside;
try{inside=JSON.parse(e.getAttribute('data-inside'))}catch(x){return}
inside.members.forEach(function(m){now[m.key]={lead:id==='lead',state:m.state,sign:m.sign||'',unsure:false};if(b&&b[4])looks[m.key]=b[4]})});
return now}
// one arm is two lines and a hand
function arm(d,i){var l=d.arms.querySelectorAll(':scope > line'),c=d.arms.querySelectorAll(':scope > circle.hand');return l.length<4||c.length<2?null:{up:l[2*i],low:l[2*i+1],hand:c[i]}}
function sit(d,p){if(d.pose===p)return;d.pose=p;
if(!d.base){d.base=[];for(var i=0;i<2;i++){var a=arm(d,i);if(!a)return;d.base.push({x:+a.up.getAttribute('x1'),hx:+a.low.getAttribute('x2'),hy:+a.low.getAttribute('y2')})}d.lean=d.ppl.querySelector('.lean')}
for(var j=0;j<2;j++){var m=arm(d,j),b=d.base[j],x=b.hx,y=b.hy;
if((p==='a'&&!j)||(p==='b'&&j))y-=1.2;
if(p==='lean'){y-=1.5;x+=j?-1:1}
if(p==='drink'&&j){x=3;y=-32}
set(m.low,'x2',x);set(m.low,'y2',y);set(m.hand,'cx',x);set(m.hand,'cy',y);set(m.up,'x1',b.x-(p==='lean'?1.4:0))}
if(d.lean)set(d.lean,'transform',p==='lean'?'rotate(-6 0 -11)':'');
if(p==='drink'){if(!d.cup){d.cup=document.createElementNS(NS,'rect');[['x',.4],['y',-36],['width',5.4],['height',6],['rx',1],['fill','#f4efe6'],['class','cup']].forEach(function(q){d.cup.setAttribute(q[0],q[1])})}d.arms.appendChild(d.cup)}else if(d.cup)d.cup.remove()}
/* ---------- walkers ---------- */
function figure(l){var g=document.createElementNS(NS,'g');g.setAttribute('class','wk walker');g.setAttribute('pointer-events','none');
var leg=function(s){return '<g class="leg'+(s?' b':' a')+'"'+(s?' style="display:none"':'')+'><path d="M-3.4,-17 L'+(-3.4-s)+',-2.5 M3.4,-17 L'+(3.4+s)+','+(s?-4:-2.5)+'" stroke="#2F3350" stroke-width="5" stroke-linecap="round"/><path d="M'+(-4.6-s)+',-1.6 h3.4 M'+(2.6+s)+','+(s?-3:-1.6)+' h3.4" stroke="#26222a" stroke-width="3" stroke-linecap="round"/></g>'};
var side=function(d){return '<path d="M'+(d*7)+',-33 L'+(d*10.5)+',-21" stroke="'+l.shirt+'" stroke-width="4.5" stroke-linecap="round" fill="none"/><circle cx="'+(d*10.5)+'" cy="-21" r="2.3" fill="'+l.skin+'"/>'};
g.innerHTML='<ellipse class="cast" cx="0" cy="0" rx="17" ry="6" style="--r:17"/><g transform="scale(1.5)">'+leg(0)+leg(3.5)+'<g transform="translate(0,-36)">'+l.torso+'</g>'+side(-1)+side(1)+'<g transform="translate(0,-44)">'+l.head+'</g></g>';
return g}
// desks and walls in front of a walker are drawn after it
function put(w,x,y,z,lv){var s=scene(),world=s&&s.querySelector('#world');if(!world)return;
var room=lv<0?null:map.r.find(function(r){return r[4]===lv&&Math.abs(x-r[1])<=r[3]/2&&Math.abs(y-r[2])<=r[3]/2}),parent=world,before=null,px=(x-y)*30,py=(x+y)*15-z;
var plates=world.querySelectorAll(':scope > .plate,:scope > .tower'),stand=map.r.concat(map.t||[]);
if(room){var plate=[].find.call(plates,function(p){return p.getAttribute('data-plate')===room[0]});
if(plate){parent=plate.querySelector('.body');py=(x+y)*15;
before=[].find.call(parent.querySelectorAll(':scope > .agent'),function(a){var c=a.querySelector('.cast');return c&&+c.getAttribute('cy')-3>py})||parent.querySelector(':scope > .who')}}
else if(lv<0){// a walker on a stair is drawn just after the flight under its feet: flights stand behind some offices and before others
var st=[].slice.call(world.querySelectorAll(':scope > .stairs')),on=st.filter(function(e){var b=e.getBBox();return px>=b.x&&px<=b.x+b.width&&py>=b.y&&py<=b.y+b.height}),last=(on.length?on:st).pop();before=last?last.nextElementSibling:null}
else{before=[].find.call(plates,function(p){var id=p.getAttribute('data-plate')||p.getAttribute('data-tower'),r=stand.find(function(q){return q[0]===id});return r&&(r[1]-r[3]/2>x||r[2]-r[3]/2>y)&&r[1]+r[2]>x+y});
if(!before&&x+y<0.4)before=world.querySelector(':scope > .alfred')}
if(before===w.el)before=w.el.nextSibling;
if(w.el.parentNode!==parent||w.el.nextSibling!==before)parent.insertBefore(w.el,before||null);
set(w.el,'transform','translate('+Math.round(px*10)/10+','+Math.round(py*10)/10+')')}
function seated(key,show){desks.forEach(function(d){if(d.key!==key)return;var v=show?'':'none';if(d.ppl.style.display!==v){d.ppl.style.display=v;d.arms.style.display=v}})}
function gone(key){var w=walkers[key];if(!w)return;w.el.remove();delete walkers[key];seated(key,true)}
function step(at){frame=0;if(off())return stop();
Object.keys(walkers).forEach(function(k){var w=walkers[k];if(w.t0==null)w.t0=at;var sec=(at-w.t0)/1000,go=w.len/SPEED,back=sec>go+1.2,d=back?w.len-(sec-go-1.2)*SPEED:Math.min(w.len,sec*SPEED);
if(back&&d<=0)return gone(k);
var i=1,n=0,p=w.path;for(;i<p.length-1;i++){var l=Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]);if(n+l>=d)break;n+=l}
var a=p[i-1],b=p[i],q=Math.min(1,Math.max(0,(d-n)/(Math.hypot(b[0]-a[0],b[1]-a[1])||1)));
put(w,a[0]+(b[0]-a[0])*q,a[1]+(b[1]-a[1])*q,a[2]+(b[2]-a[2])*q,a[3]===b[3]?a[3]:-1);
var f=sec>go&&!back?0:Math.floor(sec/0.28)%2;if(f!==w.f){w.f=f;w.el.querySelector('.leg.a').style.display=f?'none':'';w.el.querySelector('.leg.b').style.display=f?'':'none'}});
run()}
function run(){if(!frame&&Object.keys(walkers).length)frame=requestAnimationFrame(step)}
function walk(e,old){if(walkers[e.who]||!admits(Object.keys(walkers).length,e))return;
var walk={who:e.who,to:e.to,from:map.s[e.who]||(old&&old.s[e.who])},look=looks[e.who],path=look&&onward(map,walk);
if(!path)return;
walk.el=figure(look);walk.path=path;walk.len=length(path);walk.t0=null;walk.f=0;walkers[e.who]=walk}
/* ---------- the clock and the redraws ---------- */
function redraw(){var s=scene(),g=s&&s.querySelector('#walkers'),old=map;
var data=g?g.getAttribute('data-map'):null,anew=data!==drawn;drawn=data;
try{map=data?JSON.parse(data):null}catch(e){map=null}
var now=read(),t=Date.now();
if(off()||!map){Object.keys(walkers).forEach(gone);was=null;return}
// the floor moved under a walk: it goes on over the floor as it is drawn now, or ends
if(anew)Object.keys(walkers).forEach(function(k){var w=walkers[k],p=onward(map,w);if(p){w.path=p;w.len=length(p)}else gone(k)});
if(was&&t-alive<10000&&t>quietUntil)events(was,now).forEach(function(e){walk(e,old)});
was=now;alive=t;
Object.keys(walkers).forEach(function(k){seated(k,false)});
start();run()}
function beat(){var t=Date.now();if(t-alive>10000)quietUntil=t+2500;alive=t;tick++;
desks.forEach(function(d){if(d.types&&!walkers[d.key])sit(d,pose(d.key,tick))})}
// with nobody typing the clock only looks now and then whether the machine has slept
function start(){if(off())return;var ms=pace(desks.filter(function(d){return d.types}).length);if(timer&&every===ms)return;clearInterval(timer);every=ms;alive=Date.now();timer=setInterval(beat,ms)}
function stop(){clearInterval(timer);timer=0;if(frame)cancelAnimationFrame(frame);frame=0;Object.keys(walkers).forEach(gone);desks.forEach(function(d){if(d.pose!=='rest')sit(d,'rest')});was=null}
function changed(){if(off())return stop();quietUntil=Date.now()+2500;alive=Date.now();was=read();start()}
document.addEventListener('visibilitychange',changed);
if(still.addEventListener)still.addEventListener('change',changed);
new MutationObserver(redraw).observe(F,{childList:true});
if(scene())redraw();
})();
