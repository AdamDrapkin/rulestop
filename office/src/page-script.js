(function(){
// The key comes in the address after '#', which is never sent. It is kept for this tab and this port only, and taken out of the address.
var KEY='',km=location.hash.match(/^#k=([0-9a-f]+)$/);try{if(km)sessionStorage.setItem('office-key',km[1]);KEY=sessionStorage.getItem('office-key')||''}catch(e){KEY=km?km[1]:''}if(km)history.replaceState(null,'',location.pathname);
addEventListener('hashchange',function(){if(/^#k=/.test(location.hash))location.reload()});
var h=document.documentElement,F=document.getElementById('floor'),phone=matchMedia('(max-width:600px),(max-height:500px) and (max-width:1199px) and (pointer:coarse),(pointer:coarse) and (max-width:850px),(pointer:coarse) and (max-width:999px) and (orientation:landscape),(pointer:coarse) and (max-width:1100px) and (min-aspect-ratio:4/5) and (max-aspect-ratio:5/4),(pointer:coarse) and (max-width:1100px) and (max-height:599px)'),M=null,floorKey='',home=null,vb=null,m0=1,sel='';
var $=function(s){return document.querySelector(s)},$$=function(s){return document.querySelectorAll(s)};
function svg(){return document.getElementById('scene')}
function place(){var s=svg();if(!s)return;var m=s.getScreenCTM();if(!m)return;var full=h.classList.contains('floor'),sc=phone.matches&&!full?scrollY:0,rc=function(e){return e.getBoundingClientRect()},abs=function(e){return getComputedStyle(e).position==='absolute'?sc:0};
$$('#tags [data-x]').forEach(function(e){var p=new DOMPoint(+e.dataset.x,+e.dataset.y).matrixTransform(m);e.style.left=Math.round(p.x)+'px';e.style.top=Math.round(p.y+abs(e))+'px'});
$$('#tags .tag').forEach(function(e){e.classList.remove('mark','gone','off')});
var at=$('.tag.at'),ah=s.querySelector('.alfred .head');if(at&&ah){var hr=rc(ah);at.style.left=Math.round(hr.left+hr.width/2)+'px';at.style.top=Math.round(hr.top-10+abs(at))+'px'}
if(!phone.matches){var bx=[].map.call(s.querySelectorAll('.ppl,.prop,.sign'),rc);$$('#tags .tag.rt').forEach(function(e){var x0=parseFloat(e.style.left),y0=parseFloat(e.style.top),tries=[[0,0]];for(var k=4;k<=24;k+=4){var a=k*.894,q=k*.447;tries.push([-a,q],[a,q],[-a,-q],[a,-q],[0,-k])}for(var i=0;i<tries.length;i++){e.style.left=x0+tries[i][0]+'px';e.style.top=y0+tries[i][1]+'px';var r=rc(e);if(!bx.some(function(b){return r.left<b.right&&b.left<r.right&&r.top<b.bottom&&b.top<r.bottom}))return}e.style.left=x0+'px';e.style.top=y0+'px'})}
if(phone.matches&&full){if(marking()){marks(rc);return}apart(rc)}
stack(rc);
var close=!full&&m.a>=m0*1.5;$$('.tag.tk').forEach(function(e){e.classList.toggle('on',close||sel===e.dataset.room)});
var taken=[].map.call($$('#tags .tag.rt,#tags .tag.at,#scene .head,#scene .badge'),rc).filter(function(r){return r.width});[].slice.call($$('#tags .tag.tk.on')).sort(function(a,b){return parseFloat(b.style.top)-parseFloat(a.style.top)}).forEach(function(e){var y=parseFloat(e.style.top),r;for(var i=0;i<40;i++){e.style.top=y-i*5+'px';r=rc(e);if(!taken.some(function(q){return r.left<q.right&&q.left<r.right&&r.top<q.bottom&&q.top<r.bottom}))break}taken.push(rc(e))});plates(rc);uncover();signs();if(phone.matches&&full)outside(m)}
// desks stand close on a small screen: a second lead's label that would lie over another goes under it
function stack(rc){var taken=[];[].forEach.call($$('#tags .tag.ld'),function(e){var y=parseFloat(e.style.top),r=rc(e);for(var i=0;i<8&&taken.some(function(q){return over(r,q)});i++){e.style.top=(y+=r.height+2)+'px';r=rc(e)}taken.push(r)})}
// the whole-floor view, scaled so small that each room's signs are one, on its name
function far(){return phone.matches&&h.classList.contains('floor')&&svg().getScreenCTM().a<.5}
// while the whole phone floor is in view, a room's sign is its mark and the number; names and words come with a zoom or a room button. The words stay for a screen reader.
var wholeK=0,tapped=false;
function marking(){return !tapped&&svg().getScreenCTM().a<wholeK*1.4}
function inview(x,y,R){return x>=0&&x<=R.right&&y>=R.top&&y<=R.low}
function shared(a,b){return Math.max(0,Math.min(a.right,b.right)-Math.max(a.left,b.left))*Math.max(0,Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top))}
function group(r,mine){var g=document.createElement('span'),kind=(mine[0].className.match(/sg-(need|error|stopped|silent|done)/)||[])[0];
if(mine.some(function(e){return e.classList.contains('sg-need')}))kind='sg-need';
g.className='tag sg sg-group '+kind;g.dataset.room=r;g.dataset.card='r:'+r;g.dataset.n=mine.length;g.innerHTML='<i class="sh" aria-hidden="true"></i>'+mine.length+(mine.length===1?' needs ':' need ')+(mine.every(function(e){return e.classList.contains('sg-need')})?'you':'a look');document.getElementById('tags').appendChild(g);return g}
// Name and role just over each of ours. A plate takes a free place that covers no face, number or other plate, and moves a
// room's name up out of its way; with no free place, or people too small to read, it steps back.
function plates(rc){var s=svg(),over=function(r,q){return r.left<q.right&&q.left<r.right&&r.top<q.bottom&&q.top<r.bottom},heads=[].map.call(s.querySelectorAll('.head,.badge'),rc).filter(function(r){return r.width}),taken=[].map.call($$('#tags .tag.at,#tags .tag.tk.on'),rc).filter(function(r){return r.width});
var face=[].map.call(s.querySelectorAll('.head'),rc).filter(function(r){return r.width})[0],small=!face||face.height<9,desk=$('.tag.rp.desk'),ah=s.querySelector('.alfred .head');if(desk&&ah){var hr=rc(ah),m=rc(desk);desk.style.left=Math.round(hr.left+hr.width/2)+'px';desk.style.top=Math.round(parseFloat(desk.style.top)+hr.top-2-m.bottom)+'px'}
[].slice.call($$('#tags .tag.rp')).forEach(function(e){e.style.visibility='';if(small){e.style.visibility='hidden';return}var x0=parseFloat(e.style.left),y0=parseFloat(e.style.top),w=rc(e).width,on=x0>=0&&x0<=innerWidth,cut=x0+w/2>0&&x0-w/2<innerWidth;
// a plate stays inside the screen; one whose person is off it goes wholly off
var fit=function(x){return on?Math.max(w/2+2,Math.min(innerWidth-w/2-2,x)):cut&&(x-w/2<0||x+w/2>innerWidth)?-9999:x};
var tries=[[0,0],[0,-10],[0,-20],[-w/3,0],[w/3,0],[-w/3,-16],[w/3,-16],[0,-32],[-w/2,-8],[w/2,-8],[0,-46]];for(var i=0;i<tries.length;i++){e.style.left=fit(x0+tries[i][0])+'px';e.style.top=y0+tries[i][1]+'px';var r=rc(e);if(!heads.concat(taken).some(function(q){return over(r,q)})){taken.push(r);return}}e.style.visibility='hidden'});
[].forEach.call($$('#tags .tag.rt'),function(e){for(var i=0;i<6;i++){var r=rc(e),hit=taken.concat(heads).filter(function(q){return over(r,q)})[0];if(!hit)return;e.style.top=parseFloat(e.style.top)-(r.bottom-hit.top+2)+'px'}})}
function marks(rc){$$('#tags .sg-group').forEach(function(e){e.remove()});
$$('#tags .tag.ld,#tags .tag.rp').forEach(function(e){e.classList.add('gone')});
var R=room(),P=panels(),people=[].map.call($$('#scene .ppl'),rc).filter(function(r){return r.width}),floors={},taken=[];
$$('#scene .plate').forEach(function(p){floors[p.dataset.plate]=rc(p.querySelector('.selring'))});
var at=$('.tag.at');if(at){var n=at.textContent.match(/\d+/);if(n)at.dataset.n=n[0];at.classList.add('mark');at.style.visibility='';var a=rc(at);if(inview(a.left+a.width/2,a.bottom+10,R))taken.push(a);else at.classList.add('off')}
[].slice.call($$('#tags .tag.rt')).forEach(function(chip){var id=chip.dataset.room,f=floors[id];if(!f)return;chip.style.visibility='';
var mine=[].slice.call($$('#tags .tag.sg[data-room="'+id+'"]'));mine.forEach(function(e){e.style.display='';e.style.visibility='';e.removeAttribute('data-stem')});
var sign=mine.length>1?group(id,mine):mine[0]||chip,rest=mine.concat(chip).filter(function(e){return e!==sign});
sign.classList.add('mark');rest.forEach(function(e){e.classList.add('gone')});
var cx=(f.left+f.right)/2,cy=(f.top+f.bottom)/2;
if(!inview(cx,cy,R)){[sign].concat(rest).forEach(function(e){e.classList.add('off')});return}
// the mark stands on or by its own room, in the place with the least of a person or another mark under it
var w=sign.offsetWidth,ht=sign.offsetHeight,qx=f.width/4,qy=f.height/4,spots=[[cx,f.top+4],[cx,f.top-6],[cx,f.bottom+ht/2],[cx-qx,cy-qy],[cx+qx,cy-qy],[cx-qx,cy+qy+ht],[cx+qx,cy+qy+ht],[f.left+w/2,cy+ht/2],[f.right-w/2,cy+ht/2],[cx,f.bottom+ht],[cx,f.top-18],[cx-qx*1.5,cy-qy],[cx+qx*1.5,cy-qy]],best=spots[0],cost=Infinity;
spots.forEach(function(p,i){var b={left:p[0]-w/2,right:p[0]+w/2,top:p[1]-ht,bottom:p[1]},c=i;
people.forEach(function(q){c+=shared(b,q)*2000/Math.max(1,(q.right-q.left)*(q.bottom-q.top))});taken.forEach(function(q){c+=shared(b,q)*50});P.forEach(function(q){c+=shared(b,q)*100});
if(b.left<2||b.right>R.right-2||b.top<R.top||b.bottom>R.low)c+=1e6;if(c<cost){cost=c;best=p}});
[sign].concat(rest).forEach(function(e){e.style.left=best[0]+'px';e.style.top=best[1]+'px'});taken.push(rc(sign))})}
// zoomed in: a room or a person that is not in the view has no sign, so nothing is piled at the edge
function outside(m){var R=room();$$('#tags .tag[data-room]').forEach(function(e){var x,y;
if(e.matches('.sg:not(.sg-group),.ld')){var p=new DOMPoint(+e.dataset.x,+e.dataset.y).matrixTransform(m);x=p.x;y=p.y}
else{var ring=$('#scene .plate[data-plate="'+e.dataset.room+'"] .selring');if(!ring)return;var f=ring.getBoundingClientRect();x=(f.left+f.right)/2;y=(f.top+f.bottom)/2;
if(f.width<=R.right&&(f.left<0||f.right>R.right))x=-1}
if(!inview(x,y,R))e.classList.add('off')})}
// on the phone floor the rooms stand close: a name that would lie over another takes the nearest free place, leaving room over it for the room's sign
function apart(rc){var taken=[],tries=[],heads=[].map.call($$('#scene .head,#scene .badge'),rc).filter(function(r){return r.width});for(var y=-128;y<=128;y+=4)for(var x=-96;x<=96;x+=8)tries.push([x,y]);tries.sort(function(a,b){return Math.abs(a[0])+Math.abs(a[1])*1.5-Math.abs(b[0])-Math.abs(b[1])*1.5});
var room=function(e){return far()&&e.dataset.room&&$('#tags .tag.sg[data-room="'+e.dataset.room+'"]')?1:0};
[].slice.call($$('#tags .tag.at,#tags .tag.rt')).sort(function(a,b){return room(b)-room(a)}).forEach(function(e){var x0=parseFloat(e.style.left),y0=parseFloat(e.style.top),signed=room(e),r,s;
for(var i=0;i<=tries.length;i++){var t=tries[i]||[0,0];e.style.left=x0+t[0]+'px';e.style.top=y0+t[1]+'px';r=rc(e);var mid=(r.left+r.right)/2;s=signed?{left:mid-58,right:mid+58,top:r.top-30,bottom:r.top}:null;
if(i===tries.length||!taken.some(function(q){return over(r,q)||s&&over(s,q)})&&!(s&&heads.some(function(q){return over(s,q)})))break}taken.push(r);if(s)taken.push(s)})}
// Each sign takes the nearest free place above its own head; one that had to move keeps a stem back to it. No stem runs
// through a name or another sign. Where a sign cannot be placed like that, its room's signs become one: "2 need a look".
function signs(){$$('#tags .sg-group').forEach(function(e){e.remove()});
var els=[].slice.call($$('#tags .tag.sg'));els.forEach(function(e){e.style.display='';e.style.visibility=''});els=els.filter(function(e){return e.offsetWidth});if(!els.length)return;
var rc=function(e){return e.getBoundingClientRect()},P=panels(),seen=function(r){return r.width},names=[].map.call($$('#tags .tag.rt,#tags .tag.at,#tags .tag.tk.on,#tags .tag.rp'),function(e){return getComputedStyle(e).visibility==='hidden'?{width:0}:rc(e)}).filter(seen),
fixed=names.concat([].map.call($$('#scene .head,#scene .badge'),rc).filter(seen),P),
spots=els.map(function(e){return {e:e,room:e.dataset.room,x:parseFloat(e.style.left),y:parseFloat(e.style.top)}}).filter(function(s){
// nobody to point at: the head is off the screen or under a panel
var here={left:s.x-1,right:s.x+1,top:s.y-1,bottom:s.y+1},gone=P.some(function(q){return over(here,q)});
if(gone)s.e.style.display='none';
// a head off the screen keeps its sign above it, to be found by dragging
s.on=s.x>=0&&s.x<=innerWidth&&s.y>=0&&s.y<=innerHeight;return !gone}).sort(function(a,b){return b.y-a.y});
var one=far(),near=[];for(var j=0;j<=13;j++)for(var i=-7;i<=7;i++)near.push([i*24,-j*13]);near.sort(function(a,b){return Math.abs(a[0])*1.3+Math.abs(a[1])-Math.abs(b[0])*1.3-Math.abs(b[1])});
var grouped={},made={};
function along(x0,y0,x1,y1,list){var n=Math.ceil(Math.hypot(x1-x0,y1-y0)/3);for(var k=1;k<n;k++){var px=x0+(x1-x0)*k/n,py=y0+(y1-y0)*k/n;if(list.some(function(q){return px>q.left-1&&px<q.right+1&&py>q.top-1&&py<q.bottom+1}))return true}return false}
for(var round=0;round<12;round++){
var list=spots.filter(function(s){return !grouped[s.room]});spots.forEach(function(s){if(grouped[s.room])s.e.style.display='none'});
Object.keys(made).forEach(function(r){list.push(made[r])});list.sort(function(a,b){return b.y-a.y});
var boxes=[],stems=[],failed={},again=false;
list.forEach(function(s){if(one&&!s.group){failed[s.room]=1;again=true;return}var w=s.e.offsetWidth,ht=s.e.offsetHeight,d=null;
for(var i=0;i<near.length&&!d;i++){var nx=s.x+near[i][0],ny=s.y+near[i][1],b={left:nx-w/2-2,right:nx+w/2+2,top:ny-ht-2,bottom:ny+2};
if(s.on&&(b.left<2||b.right>innerWidth-2||b.top<2))continue;
if(fixed.some(function(q){return over(b,q)})||boxes.some(function(q){return over(b,q)}))continue;
if(stems.some(function(t){return along(t[0],t[1],t[2],t[3],[b])}))continue;
if(Math.hypot(near[i][0],near[i][1])>10&&along(s.x,s.y,nx,ny,names.concat(boxes)))continue;d=near[i]}
if(!d){if(!s.group){failed[s.room]=1;again=true}d=[0,0]}
var x=s.x+d[0],y=s.y+d[1];if(one&&s.on)x=Math.max(w/2+2,Math.min(innerWidth-w/2-2,x));s.e.style.left=x+'px';s.e.style.top=y+'px';boxes.push({left:x-w/2,right:x+w/2,top:y-ht,bottom:y});
var len=Math.hypot(d[0],d[1]);if(len>10){stems.push([s.x,s.y,x,y]);s.e.setAttribute('data-stem','');s.e.style.setProperty('--len',Math.round(len)+'px');s.e.style.setProperty('--ang',Math.atan2(d[0],-d[1])+'rad')}else s.e.removeAttribute('data-stem')});
if(!again)return;
Object.keys(failed).forEach(function(r){grouped[r]=1;var mine=spots.filter(function(s){return s.room===r}),chip=$('#tags .tag.rt[data-room="'+r+'"]'),c=chip&&rc(chip),g=group(r,mine.map(function(s){return s.e}));
// over the room's own name, so that it is read with it
made[r]={e:g,room:r,group:true,on:one,x:c&&c.width?c.left+c.width/2:mine[0].x,y:c&&c.width?c.top-3:mine[0].y}})}}
// the space clear of the panels; the floor itself fills the whole window, so it is never cut in a straight line
var barh=52,striph=104; // the heights of the top bar and the Done today strip, each one row
function clear(){return {left:72,top:barh+32,width:Math.max(200,innerWidth-504),height:Math.max(200,innerHeight-barh-striph-64)}}
// v is what shows in the clear space
function set(v){vb=v;var s=svg();if(s){var b=v;if(!phone.matches){var c=clear(),k=Math.min(c.width/v[2],c.height/v[3]);b=[v[0]+v[2]/2-(c.left+c.width/2)/k,v[1]+v[3]/2-(c.top+c.height/2)/k,innerWidth/k,innerHeight/k]}s.setAttribute('viewBox',b.join(' '));place()}}
function panels(){return [].map.call($$(phone.matches?'#top,.chips,.tabs':'#top,#slab,#strip,.zoom'),function(e){return e.getBoundingClientRect()}).filter(function(r){return r.width&&r.height})}
function over(a,b){return a.left<b.right&&b.left<a.right&&a.top<b.bottom&&b.top<a.bottom}
// a name never lies over a panel; a name plate that stepped back stays back
function uncover(){var P=panels();$$('#tags .tag:not(.sg)').forEach(function(e){if(!e.classList.contains('rp'))e.style.visibility='';var r=e.getBoundingClientRect();if(r.width&&P.some(function(q){return over(r,q)}))e.style.visibility='hidden'})}
function held(v){if(!phone.matches||!h.classList.contains('floor'))return v;var b=svg().querySelector('#world').getBBox(),cx=b.x+b.width/2,cy=b.y+b.height/2,dx=v[0]+v[2]/2-cx,dy=v[1]+v[3]/2-cy,s=Math.abs(dx)/b.width+Math.abs(dy)/b.height;
if(s<=.42)return v;return [cx+dx*.42/s-v[2]/2,cy+dy*.42/s-v[3]/2,v[2],v[3]]}
function zoom(k){var w=vb[2]*k,hh=vb[3]*k;set([vb[0]+(vb[2]-w)/2,vb[1]+(vb[3]-hh)/2,w,hh])}
function select(id){sel=id;var s=svg();if(s)s.querySelectorAll('.plate').forEach(function(p){p.classList.toggle('sel',p.dataset.plate===id)});place()}
function go(id){touched=true;tapped=true;var s=svg(),p=s&&s.querySelector('.plate[data-plate="'+id+'"]');if(!p)return;var b=p.querySelector('.selring').getBBox(),R=room(),mid=(R.top+R.low)/2,k=Math.min(R.right*.56/b.width,(R.low-R.top)*.6/b.height),lift=+p.getAttribute('transform').split(',')[1].replace(')','');set([b.x+b.width/2-R.right/2/k,b.y+lift+b.height/2-mid/k,innerWidth/k,innerHeight/k]);select(id)}
// the "Needs you" tab: its heading, or where there is none, the words for why
function needs(move){var on=phone.matches&&location.hash==='#needs',head=document.getElementById('needs'),n=document.getElementById('noneeds');n.hidden=!on||!!head||!M;
if(!n.hidden)n.lastElementChild.textContent=M.needs?M.lists.needs[0].what:M.said===M.boss?"Can't tell right now whether anything waits for you.":'Nothing is waiting for you.';
if(on&&move&&M)(head||n).scrollIntoView()}
// the phone floor opens on all of it, between the name bar and the room buttons; names keep their size, so it steps back until they fit too (signs keep themselves on the screen)
function room(){var t=$('.tabs').getBoundingClientRect(),low=$('.chips').getBoundingClientRect().top;return {right:t.height>t.width?t.left-4:innerWidth,top:$('#top').getBoundingClientRect().bottom,low:low>0?low:innerHeight}}
function whole(){var s=svg(),b=s.querySelector('#world').getBBox(),H=innerHeight,V=innerWidth,R=room(),W=R.right,top=R.top+(H<=500?14:22),low=R.low-8,k=Math.min((W-8)/b.width,(low-top)/b.height,.9);
wholeK=1e9;tapped=false;
var n=s.querySelectorAll('.plate[data-near]');if(n.length){wholeK=k;var x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;[].concat([].slice.call(n),[s.querySelector('.alfred')]).forEach(function(p){var r=(p.querySelector('.selring')||p).getBBox(),d=p.transform.baseVal.consolidate(),dy=p.classList.contains('plate')&&d?d.matrix.f:0;x0=Math.min(x0,r.x);x1=Math.max(x1,r.x+r.width);y0=Math.min(y0,r.y+dy-70);y1=Math.max(y1,r.y+r.height+dy)});
k=Math.min((W-8)/(x1-x0),(low-top)/(y1-y0),.9);tapped=true;set([(x0+x1)/2-W/2/k,(y0+y1)/2-(top+low)/2/k,V/k,H/k]);return}
for(var i=0;i<30;i++,k*=.96){set([b.x+b.width/2-W/2/k,b.y-(top+Math.max(0,low-top-b.height*k)*.25)/k,V/k,H/k]);
if([].every.call($$('#tags .tag.rt,#tags .tag.at,#tags .tag.sg'),function(e){var r=e.getBoundingClientRect(),min=R.top;return !r.width||e.matches('.off,.gone')||r.left>=0&&r.right<=W&&r.top>=min&&r.bottom<=low+8}))break}wholeK=s.getScreenCTM().a;place()}
var seenW=innerWidth,seenH=innerHeight,touched=false;
function resized(){var small=phone.matches&&innerWidth===seenW&&Math.abs(innerHeight-seenH)<=160;seenW=innerWidth;seenH=innerHeight;if(small&&vb&&h.classList.contains('floor')&&!back&&!touched){whole()}else if(small&&vb){set(vb)}else mode()}
function mode(){touched=false;var f=phone.matches&&location.hash==='#floor';h.classList.toggle('floor',f);var s=svg();
if(s){if(phone.matches&&!f)s.setAttribute('data-far','');else s.removeAttribute('data-far')}
var tab=f?1:phone.matches&&location.hash==='#needs'?2:0;$$('.tabs a').forEach(function(a,i){i===tab?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current')});
if(s){set(home.slice());m0=s.getScreenCTM().a;if(f){select('');whole()}else place()}needs(true)}
function floor(d){if(!F||d.floor.key===floorKey)return;var first=!floorKey,keep=vb,old=home&&home.join(' '),a=document.activeElement,had=a&&F.contains(a)?mark(a):'';floorKey=d.floor.key;$('#floorcss').textContent=d.floor.css;F.innerHTML=d.floor.svg;$('#tags').innerHTML=d.floor.tags;$('.chips').innerHTML=d.floor.chips.replace(/^<nav[^>]*>|<\/nav>$/g,'');
home=svg().getAttribute('data-home').split(' ').map(Number);if(window.__paint)window.__paint();if(first||old!==home.join(' '))mode();else{set(keep);if(phone.matches&&!h.classList.contains('floor'))svg().setAttribute('data-far','');select(sel)}if(onKey){var at_=anchor(onKey);if(at_&&at_.join()!==onAt)set(aim(onKey))}if(had){var n=document.querySelector(had);if(n){redrawing=true;n.focus();redrawing=false}}}
function age(){if(!M)return;var s=Math.max(0,Math.round((Date.now()-last_ok)/1000)),old=s>30,t=old?'Stopped updating at '+M.clock:'Updated '+s+' s ago';var w=old?M.boss:M.said;$$('.said,.sentence').forEach(function(e){if(e.textContent!==w)e.textContent=w});$$('.updated,.phone.end').forEach(function(e){e.textContent=t;e.classList.toggle('old',old)})}
var last={},last_ok=Date.now();function fill(sel,key,html){if(last[key]===html)return;last[key]=html;var e=$(sel);if(e){var a=document.activeElement,k=a&&e.contains(a)?mark(a).replace(/^(#slab|#strip|\.biz) /,''):'';e.innerHTML=html;e.hidden=!html;if(k){var n=e.querySelector(k);if(n)n.focus()}}}
// on a computer the side panel ends between two rows: a row that the edge would cut starts below it
function endWhole(){var s=$('#slab');if(!s)return;[].forEach.call(s.querySelectorAll('[data-pushed]'),function(e){e.style.marginTop='';e.removeAttribute('data-pushed')});if(phone.matches||s.hidden||s.scrollTop)return;
for(var i=0;i<8;i++){var edge=s.getBoundingClientRect().bottom-1,cut=[].filter.call(s.querySelectorAll('li,p,.head,.foot,button.see'),function(e){var r=e.getBoundingClientRect();return r.height&&r.top<edge-1&&r.bottom>edge+1})[0];
if(!cut)return;cut.style.marginTop=(parseFloat(getComputedStyle(cut).marginTop)+Math.ceil(edge-cut.getBoundingClientRect().top)+2)+'px';cut.setAttribute('data-pushed','')}}
// the tab's badge is asked for by name: the number plates on the floor carry the class too
function apply(d){M=d;last_ok=d.kept?0:Date.now();document.title=d.name;fill('#slab','slab',d.slab);fill('#strip','strip',d.strip);fill('.biz','biz',d.strip);endWhole();
var b=$('.tabs b.badge');if(b){b.textContent=d.needs;b.hidden=!d.needs}floor(d);deskPapers();if(window.OfficePlanes)OfficePlanes.take(d.orders);tell(d.events);follow();needs(!seen);seen=true;age()}
// notices from the computer: off until switched on, asked for only on that click, and they carry no message text
var note=false,N=window.isSecureContext===false?null:window.Notification,SW=N&&navigator.serviceWorker;try{note=!!N&&N.permission==='granted'&&localStorage.getItem('office-notify')==='1'}catch(e){}
// what arrives and what does not, said where the button is
function noteWords(){if(window.isSecureContext===false)return 'No notices at this address. A browser gives them only over https, or on the computer that runs the office.';
if(!N)return /iP(hone|ad|od)/.test(navigator.userAgent)?'No notices in this iPhone or iPad tab. It gives them only to a page on the home screen: the button at the foot of this page says how.':'This browser shows no notices.';
if(N.permission==='denied')return 'Notices are blocked. Allow them for this page in the browser\'s settings.';
return 'A notice comes only while this page is open and not in front, for as long as the browser keeps it running. A closed page gets none, unless you switch on alerts while the page is closed, under Alerts.'}
// a phone shows a notice only through a service worker; it is registered on the press and removed when switched off
function noteWorker(on){if(!SW)return;if(on)SW.register('/notice-worker.js').catch(function(){});else if(!window.officeKeeps)SW.getRegistration().then(function(r){if(r)r.unregister()}).catch(function(){})}
function noteShow(){var w=noteWords();$$('.notewords').forEach(function(p){p.textContent=w});$$('.notify').forEach(function(b){b.title=w;b.hidden=!N;b.setAttribute('aria-pressed',note);b.textContent=N&&N.permission==='denied'?'Notices blocked':'Notify me'})}
function noteSet(on){note=on;noteWorker(on);try{localStorage.setItem('office-notify',on?'1':'0')}catch(e){}noteShow()}
$$('.notify').forEach(function(b){b.addEventListener('click',function(){if(note)noteSet(false);else if(N.permission==='granted')noteSet(true);else N.requestPermission().then(function(p){noteSet(p==='granted')})})});noteShow();if(note)noteWorker(true);
// what the bell hears: alerts.js keeps which event has rung; a notice says nothing that is in a file
window.officeNotice={on:function(){return note},ring:function(kind){if(!note||!(document.hidden||!document.hasFocus()))return;var o={body:kind==='need'?'Someone needs you.':'Work is stuck.',tag:'office-'+kind};
try{new N('Office',o)}catch(e){if(SW)SW.getRegistration().then(function(r){if(r)return r.showNotification('Office',o)}).catch(function(){})}}};
function tell(list){window.officeEvents=list||[];if(window.officeTake)officeTake(window.officeEvents)}
var seen=false,busy=false,again=false;function load(){if(busy){again=true;return}busy=true;officeFetch('/state.json',{cache:'no-store',headers:{'x-office-key':KEY}}).then(function(r){if(r.status===403)$$('.said,.sentence').forEach(function(e){e.textContent='Open the office with the address shown where it was started.'});return r.ok?r.json():null}).then(function(d){if(d){apply(d);renewed(d)}}).catch(function(){}).then(function(){busy=false;if(again){again=false;load()}})}
// after an update of the office the open page loads itself again, but never over typing or an open card: then it waits
var made='';function renewed(d){if(!d.made)return;made=made||d.made;var a=document.activeElement;
if(made!==d.made&&!(a&&a.matches('textarea,select,[contenteditable],input:not([type=checkbox]):not([type=radio])'))&&![].some.call($$('[role="dialog"]'),function(e){return e.getClientRects().length}))location.reload()}
setInterval(load,1000);setInterval(age,1000);
function post(url,body){return officeFetch(url,{method:'POST',headers:{'content-type':'application/json','x-office-key':KEY},body:JSON.stringify(body)}).then(function(r){return r.ok?r.json():null}).then(function(d){if(d){apply(d)}return d})}
var pop=$('#pop'),view=null,drawn='',from=null;
// moving in on one person: the floor comes closer and their card stands beside them
var back=null,onKey='',onAt='',glide=0,still=matchMedia('(prefers-reduced-motion:reduce)');
function fly(to){var id=++glide,a=vb.slice(),t0=performance.now();if(still.matches){set(to);return}(function step(now){if(id!==glide)return;var k=Math.min(1,Math.max(0,(now-t0)/450)),e=k*(2-k);set(to.map(function(v,i){return k<1?a[i]+(v-a[i])*e:v}));if(k<1)requestAnimationFrame(step)})(t0)}
function anchor(key){var s=svg(),c=s&&s.querySelector('g.who[data-who="'+CSS.escape(key)+'"] ellipse');if(!c)return null;var t=c.closest('.plate').getAttribute('transform')||'';return [+c.getAttribute('cx'),+c.getAttribute('cy')+(+(t.split(',')[1]||'0').replace(')',''))]}
function aim(key){var p=anchor(key),small=phone.matches,r=small?F.getBoundingClientRect():clear(),k=2,fx=r.width*.34,fy=r.height*.52;onAt=p.join();
// on a phone the card's place is the style's: across the bottom, or at the right when the phone is sideways; the person is put in what is left
if(small){var top=$('#top').getBoundingClientRect().bottom,side=matchMedia('(max-height:500px) and (max-width:1199px) and (pointer:coarse),(max-height:500px) and (max-width:600px)').matches,w=innerWidth,H=innerHeight;k=Math.min(1.6,Math.max(1,H/520));fx=side?(w-Math.min(340,w*.5)-72)/2:w/2;fy=side?(top+H)/2+20:top+(H-Math.min(280,H*.42)-80-top)*.6;pop.style.left=pop.style.top=''}
else{pop.style.left=Math.round(r.left+fx+110)+'px';pop.style.top=Math.round(r.top+fy-170)+'px'}
return [p[0]-fx/k,p[1]-35-fy/k,r.width/k,r.height/k]}
function moveIn(key,was){if(!vb||!anchor(key))return false;if(!back)back={vb:vb.slice(),sel:was===undefined?sel:was,hash:location.hash,y:scrollY,floor:h.classList.contains('floor')};
if(phone.matches&&!h.classList.contains('floor')){history.replaceState(null,'','#floor');mode()}onKey=key;pop.className='side';fly(aim(key));return true}
function drop(){back=null;onKey='';pop.className='';pop.removeAttribute('style')}
function goBack(){if(!back)return;var b=back;drop();
if(phone.matches&&!b.floor){glide++;history.replaceState(null,'',b.hash||location.pathname);mode();scrollTo(0,b.y)}else{select(b.sel);fly(b.vb)}}
// where the card was opened from, so closing returns there even if the panel or the floor was drawn again meanwhile
function mark(e){var k=['data-open','data-sky','data-part','data-card','data-list','data-who','data-plate','data-gk'].filter(function(a){return e.hasAttribute&&e.hasAttribute(a)})[0];if(!k)return '';var box=e.closest('#slab,#strip,.biz,#floor');return (box?(box.id?'#'+box.id:'.biz')+' ':'')+(k==='data-plate'?'.plate':'')+'['+k+'="'+CSS.escape(e.getAttribute(k))+'"]'}
function shut(){if(pop.hidden)return;pop.hidden=true;goBack();if(from){var e=from.el.isConnected?from.el:from.sel&&document.querySelector(from.sel);if(e&&e.focus){redrawing=true;e.focus({preventScroll:true});redrawing=false}}from=null}
// `view` makes what is open from the newest reading, so that an open card or list follows what happens
function fillPop(html){drawn=html;pop.innerHTML='<div role="dialog" aria-modal="true"><button type="button" class="x">Close</button>'+html+'</div>';pop.hidden=false}
function show(make){if(pop.hidden){var a=document.activeElement;from=a&&a!==document.body?{el:a,sel:mark(a)}:null}view=make;fillPop(make());if(back||h.classList.contains('floor'))pop.firstChild.removeAttribute('aria-modal');pop.querySelector('.x').focus()}
function inPop(e){var s=['data-card','data-look','data-source','data-seat','data-list'].filter(function(k){return e.hasAttribute(k)}).map(function(k){return '['+k+'="'+CSS.escape(e.getAttribute(k))+'"]'}).join('');return s||(e.classList.contains('x')?'.x':e.getAttribute('href')?'[href="'+CSS.escape(e.getAttribute('href'))+'"]':'')}
function follow(){if(pop.hidden||!view)return;var html=view();if(html===drawn)return;var a=document.activeElement,k=a&&pop.contains(a)?inPop(a):'',at=[].map.call(pop.querySelectorAll('div'),function(e){return e.scrollTop});
fillPop(html);[].forEach.call(pop.querySelectorAll('div'),function(e,i){e.scrollTop=at[i]||0});if(k){var n=pop.querySelector(k)||pop.querySelector('.x');n.focus({preventScroll:true})}}
// a second run of the same agent renames its desk, so the card is looked for by either name
function cardNow(id){if(Object.hasOwn(M.cards,id))return M.cards[id];var who=id.split('#')[0],near=Object.keys(M.cards).filter(function(k){return k===who||k.indexOf(who+'#')===0})[0];return near?M.cards[near]:'<div class="pop-in"><p>This one is no longer in the office.</p></div>'}
// papers on a desk lie there until what they stand for was opened in this browser
var looked=[];try{looked=[].concat(JSON.parse(localStorage.getItem('office-looked'))||[])}catch(e){}
function deskPapers(id){if(id&&id.indexOf('d:')===0&&looked.indexOf(id)<0){looked=looked.concat(id).slice(-200);try{localStorage.setItem('office-looked',JSON.stringify(looked))}catch(e){}}$$('#floor [data-paper]').forEach(function(p){if(looked.indexOf(p.getAttribute('data-paper'))>=0)p.remove()})}
function card(id,was){if(!M||!Object.hasOwn(M.cards,id))return;deskPapers(id);deskPapers(id);var a=document.activeElement,opened=pop.hidden?(a&&a!==document.body?{el:a,sel:mark(a)}:null):from;
if(!(id.indexOf('p:')===0&&moveIn(id.slice(2),was)))goBack();show(function(){return cardNow(id)});from=opened}
var LIST={needs:['Needs you',function(x){return x.what}],running:['Running now',function(x){return x.who+': '+x.what}],stuck:['Silent',function(x){return x.who+': '+x.what}],done:['Done today',function(x){return x.at+': '+x.what}],stopped:['Stopped today',function(x){return x.at+': '+x.what}],listed:['Listed, not seated',function(x){return x.who}]};
function esc(t){var d=document.createElement('div');d.textContent=t;return d.innerHTML.replace(/"/g,'&quot;')}
document.addEventListener('click',function(e){var c=e.target.closest('[data-card]'),l=e.target.closest('[data-list]'),g=e.target.closest('[data-go]'),lk=e.target.closest('[data-look]'),st=e.target.closest('[data-seat]'),sw=e.target.closest('[data-source]');
if(e.target===pop||e.target.closest('#pop .x')){shut();return}
if(lk){post('/look',{agent:lk.dataset.agent,action:lk.dataset.look});return}
if(sw){var id=sw.dataset.source;post('/source',{source:id,hide:sw.getAttribute('aria-pressed')!=='true'});return}
if(st){post('/seat',{all:st.dataset.seat==='all'});return}
if(e.target.closest('[data-gk]')){card('alfred');return}
if(c){card(c.dataset.card);return}
// on the phone floor a room's own mark and the desk's "Needs you" mark are tapped too: the room is moved in on, or what waits is listed
var mk=e.target.closest('#tags .tag.mark,#tags .tag.rt,#tags .tag.at');if(mk){if(moved>6)return;if(!mk.classList.contains('at')){go(mk.dataset.room);return}l=mk}
if(l&&M){var k=l.dataset.list||'needs',x=LIST[k];show(function(){return '<h3>'+x[0]+'</h3><ul>'+M.lists[k].map(function(r){return '<li'+(r.card?' data-card="'+esc(r.card)+'" tabindex="0"':'')+'>'+esc(x[1](r))+'</li>'}).join('')+'</ul>'});return}
if(g){go(g.dataset.go);return}
var so=e.target.closest('#solid,#solid2');if(so){var on=h.dataset.glass!=='solid';on?h.dataset.glass='solid':delete h.dataset.glass;try{localStorage.setItem('office-solid',on?'1':'')}catch(x){}$$('#solid,#solid2').forEach(function(b){b.setAttribute('aria-pressed',on)});return}
var z=e.target.closest('.zoom');if(z&&vb){var i=[].indexOf.call($$('.zoom'),z);i===0?zoom(.8):i===1?zoom(1.25):(select(''),set(home.slice()))}});
document.addEventListener('keydown',function(e){if(e.key==='Escape')shut();
// Tab stays inside an open card
if(e.key==='Tab'&&!pop.hidden){var f=[].slice.call(pop.querySelectorAll('a[href],button,input,select,textarea,summary,[tabindex="0"]')).filter(function(x){return !x.disabled&&x.getClientRects().length}),i=f.indexOf(document.activeElement),n=e.shiftKey?(i<=0?f.length-1:i-1):(i+1)%f.length;e.preventDefault();if(f[n])f[n].focus()}
if(e.key==='Enter'||e.key===' '){var c=e.target.closest&&e.target.closest('[data-card],g[data-gk],g[data-who],g[data-plate]');if(c&&c.tagName!=='BUTTON'){e.preventDefault();if(c.dataset.who){card(M.desks[c.dataset.who])}else if(c.dataset.plate){select(c.dataset.plate);card('r:'+c.dataset.plate)}else card(c.dataset.gk?'alfred':c.dataset.card)}}});
// a finger drawn down on a sheet that stands at its top shuts it, by the sheet's own button; on a list further down it only scrolls
var SHEETS=[['#pop>div','#pop .x'],['#alerts','#alerts .al-x'],['#skypop>div','#skypop [data-s="shut"]'],['#rec','#rec-x'],['#tour .tour-card','#tour [data-t="skip"]']],pull=null;
function sheetAt(e){if(e.target.closest('input,select,textarea'))return '';for(var i=0;i<SHEETS.length;i++){var box=e.target.closest(SHEETS[i][0]);if(!box)continue;
for(var n=e.target;;n=n.parentElement){if(n.scrollTop>0)return '';if(n===box)return SHEETS[i][1]}}return ''}
addEventListener('touchstart',function(e){var x=e.touches.length===1&&sheetAt(e);pull=x?{x:e.touches[0].clientX,y:e.touches[0].clientY,shut:x}:null},{capture:true,passive:true});
// so that the browser does not take the same drag to load the page again
addEventListener('touchmove',function(e){if(!pull)return;var dx=e.touches[0].clientX-pull.x,dy=e.touches[0].clientY-pull.y;if(e.touches.length>1||dy<-10){pull=null}else if(dy>Math.abs(dx)&&e.cancelable)e.preventDefault()},{capture:true,passive:false});
addEventListener('touchcancel',function(){pull=null},true);
addEventListener('touchend',function(e){var p=pull;pull=null;if(!p)return;var dx=e.changedTouches[0].clientX-p.x,dy=e.changedTouches[0].clientY-p.y,b=dy>70&&dy>Math.abs(dx)*1.5&&$(p.shut);if(b)b.click()},true);
try{if(localStorage.getItem('office-solid'))h.dataset.glass='solid'}catch(e){}
function zoomAt(x,y,k){tapped=false;var s=svg(),p=new DOMPoint(x,y).matrixTransform(s.getScreenCTM().inverse());k=Math.max(home[2]/6/vb[2],Math.min(home[2]*2/vb[2],k));glide++;set(held([p.x+(vb[0]-p.x)*k,p.y+(vb[1]-p.y)*k,vb[2]*k,vb[3]*k]))}
F.addEventListener('wheel',function(e){touched=true;if(!svg()||!vb)return;e.preventDefault();zoomAt(e.clientX,e.clientY,Math.exp(Math.max(-200,Math.min(200,e.deltaY))*.0015))},{passive:false});
var drag=null,moved=0,fingers=new Map();[F,$('#tags')].forEach(function(on){on.addEventListener('pointerdown',function(e){touched=true;fingers.set(e.pointerId,[e.clientX,e.clientY]);drag=[e.clientX,e.clientY];moved=0})});
['pointerup','pointercancel'].forEach(function(t){addEventListener(t,function(e){fingers.delete(e.pointerId);drag=null})});
// two fingers apart or together: closer or farther, about the point between them
function pinch(){var a=Array.from(fingers.values());return [Math.hypot(a[0][0]-a[1][0],a[0][1]-a[1][1]),(a[0][0]+a[1][0])/2,(a[0][1]+a[1][1])/2]}
addEventListener('pointermove',function(e){if(!drag||!vb)return;
if(fingers.size===2&&fingers.has(e.pointerId)){var was=pinch();fingers.set(e.pointerId,[e.clientX,e.clientY]);var now=pinch();if(now[0]>0)zoomAt(now[1],now[2],was[0]/now[0]);moved+=10;return}
var k=1/svg().getScreenCTM().a,dx=e.clientX-drag[0],dy=e.clientY-drag[1];moved+=Math.abs(dx)+Math.abs(dy);drag=[e.clientX,e.clientY];set(held([vb[0]-dx*k,vb[1]-dy*k,vb[2],vb[3]]))});
F.addEventListener('click',function(e){if(moved>6||e.target.closest('[data-gk]'))return;var p=e.target.closest('.plate'),was=sel;select(p?p.dataset.plate:'');var a=e.target.closest('[data-agent-id]');if(a&&M&&M.desks[a.dataset.agentId])card(M.desks[a.dataset.agentId],was)});
// on the phone floor the view moves to whoever the keyboard is on, when that is off the screen
var redrawing=false;F.addEventListener('focusin',function(e){var t=e.target;if(redrawing||!vb||!h.classList.contains('floor')||!t.matches('g[data-who],g[data-gk],:focus-visible'))return;
var r=t.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;var R=room();if(x>40&&x<R.right-40&&y>R.top+40&&y<R.low-30)return;var k=1/svg().getScreenCTM().a;set([vb[0]+(x-innerWidth/2)*k,vb[1]+(y-innerHeight*.45)*k,vb[2],vb[3]])});
var T=$$('.tabs a');T[0].href='#';T[1].href='#floor';
// a tab is marked as it is pressed, not only once the address has changed
T.forEach(function(a){a.addEventListener('click',function(){if(a===T[1]&&h.classList.contains('floor')){if(!pop.hidden){drop();pop.hidden=true}mode();return}T.forEach(function(x){x.removeAttribute('aria-current')});a.setAttribute('aria-current','page')})});
addEventListener('hashchange',function(){if(!pop.hidden){drop();pop.hidden=true}mode()});if(window.ResizeObserver){var tall=new ResizeObserver(function(){var n=$('#top').offsetHeight,m=$('#strip').offsetHeight||104;if(phone.matches){barh=52;document.documentElement.style.removeProperty('--bar');return}if(!n||n===barh&&m===striph)return;barh=n;striph=m;document.documentElement.style.setProperty('--bar',n+'px');resized()});['#top','#strip'].forEach(function(s){tall.observe($(s))})}addEventListener('resize',resized);addEventListener('resize',endWhole);addEventListener('scroll',place);load()})();
