// The bell. window.officeAlerts = { list(), markSeen(), onChange(fn) }: what rang, newest first, each { id, type: need|stuck, text, who, at (ms), seen, card }.
// What is kept (in this browser only): one entry per event. An event that goes and comes back within GRACE is the same one, so a flicker rings nothing.
(function(){
var KEY='office-alerts',GRACE=30000,AGAIN=15*60000,MOST=60,mem=[],broken=false,first=true,subs=[],open=false,fresh={},opener=null,shown='';
// the button is a bell; the word stays in it, out of sight, and the label says it with the count
var BELL='<span class="al-word">Alerts</span><svg class="al-bell" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4z"/><path d="M10 21h4"/></svg>';
var bells=[document.getElementById('bell'),document.getElementById('bell2')].filter(Boolean),box=document.getElementById('alerts');
if(!box||!bells.length)return;
function read(){if(!broken)try{var s=JSON.parse(localStorage.getItem(KEY)||'[]');if(Array.isArray(s))return s.filter(function(x){return x&&x.id})}catch(e){}return mem}
function write(s){mem=s;try{localStorage.setItem(KEY,JSON.stringify(s));broken=false}catch(e){broken=true}}
function newest(s){return s.slice().sort(function(a,b){return b.at-a.at})}
function list(){return newest(read()).map(function(x){return {id:x.id,type:x.type,text:x.text,who:x.who,at:x.at,seen:!!x.seen,card:x.card}})}
function changed(){draw();var l=list(),k=JSON.stringify(l);if(k===shown)return;shown=k;subs.forEach(function(f){try{f(l)}catch(e){}})}
function markSeen(){var s=read();if(s.every(function(x){return x.seen}))return;s.forEach(function(x){x.seen=true});write(s);changed()}
function take(events){var now=Date.now(),s=read(),by={},here={},ring={};
s.forEach(function(x){by[x.id]=x});
(events||[]).forEach(function(e){if(!e||!e.id||here[e.id])return;here[e.id]=1;var x=by[e.id];
var again=x&&e.type!=='hello'&&((x.gone&&now-x.gone>=GRACE)||(now-x.last>=GRACE&&e.at&&e.at>x.last));
if(!x||again){if(!x){x={id:e.id};s.push(x);by[e.id]=x}x.at=e.at||now;x.seen=false;x.rung=false;x.since=now;x.twice=false}
x.type=e.type;x.text=e.text;x.who=e.who;x.card=e.card;x.gone=null;x.last=now;if(!x.since)x.since=now;
// what was there when the page opened rings no notice; later each one rings once, and only while notices are on
if(first)x.rung=true;else if(!x.rung&&!x.seen&&window.officeNotice&&officeNotice.on()){x.rung=true;x.since=now;ring[x.type]=1}
// stuck work still there AGAIN after it rang (or appeared) is told once more, seen or not, and never a third time
if(x.type==='stuck'&&!x.twice&&now-x.since>=AGAIN){x.twice=true;x.seen=false;if(window.officeNotice&&officeNotice.on()){x.rung=true;ring[x.type]=1}}});
s.forEach(function(x){if(!here[x.id]&&!x.gone)x.gone=now});
first=false;
var kept=0;s=newest(s).filter(function(x){return here[x.id]||++kept<=MOST});
write(s);
if(window.officeNotice){if(ring.need)officeNotice.ring('need');else if(ring.stuck)officeNotice.ring('stuck')}
if(open){s.forEach(function(x){if(!x.seen){fresh[x.id]=1;x.seen=true}});write(s)}
changed()}
function el(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e}
function when(ms){var d=new Date(ms),t=d.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'});return d.toDateString()===new Date().toDateString()?t:d.toLocaleDateString([],{month:'short',day:'numeric'})+', '+t}
var head=el('div','al-head'),shut=el('button','al-x','Close'),body=el('div','al-body'),drawn=null;
shut.type='button';head.appendChild(el('h2','','Alerts'));head.appendChild(shut);box.appendChild(head);box.appendChild(body);
box.setAttribute('role','dialog');box.setAttribute('aria-label','Alerts');
function draw(){var s=newest(read()),n=s.filter(function(x){return !x.seen}).length;
bells.forEach(function(b){b.hidden=false;var k=n+(open?'o':'');if(b.dataset.n===k)return;b.dataset.n=k;b.innerHTML=BELL;b.title='Alerts';if(n){var c=el('span','al-n',n>99?'99+':String(n));c.setAttribute('aria-hidden','true');b.appendChild(c)}
b.setAttribute('aria-label',n?'Alerts, '+n+' new':'Alerts, none new');b.setAttribute('aria-expanded',open);b.setAttribute('aria-haspopup','dialog')});
if(!open)return;
var named=window.officeForYou?s.map(function(x){return officeForYou.named(x.text)}):[];
var key=JSON.stringify([s.map(function(x){return [x.id,x.at,x.text,x.who,!!x.gone,!!fresh[x.id]]}),named]);if(key===drawn)return;drawn=key;
var held=body.contains(document.activeElement)?document.activeElement.dataset.id:null,top=box.scrollTop;
body.textContent='';
if(!s.length){body.appendChild(el('p','al-none','Nothing has needed you yet. A question for you, or work that gets stuck, shows up here.'));return}
var ul=el('ul');s.forEach(function(x,i){var li=el('li'),over=!!x.gone,row=el(over||!x.card?'div':'button','al-row'+(over&&x.type!=='hello'?' over':''));
if(row.tagName==='BUTTON'){row.type='button';row.setAttribute('data-card',x.card)}row.dataset.id=x.id;
var top1=el('span','al-top');top1.appendChild(el('b','al-kind k-'+x.type,x.type==='need'?'Needs you':x.type==='hello'?'Hello':'Stuck'));if(fresh[x.id])top1.appendChild(el('span','al-new','New'));
var t=el('time','',when(x.at));t.dateTime=new Date(x.at).toISOString();top1.appendChild(t);row.appendChild(top1);
row.appendChild(el('span','al-text',x.text||''));row.appendChild(el('span','al-who',(x.who||'')+(over&&x.type!=='hello'?' · no longer waiting':'')));li.appendChild(row);
// a notice that names a page for the person leads to it
if(named[i]){var go=el('a','al-open','Open it');go.href=named[i];li.appendChild(go)}ul.appendChild(li)});
body.appendChild(ul);box.scrollTop=top;
if(held!==null){var again=[].filter.call(body.querySelectorAll('button'),function(b){return b.dataset.id===held})[0];(again||shut).focus()}}
function show(b){open=true;opener=b;fresh={};drawn=null;read().forEach(function(x){if(!x.seen)fresh[x.id]=1});box.hidden=false;draw();markSeen();draw();shut.focus()}
function hide(back){if(!open)return;open=false;box.hidden=true;draw();if(back&&opener)opener.focus()}
bells.forEach(function(b){b.addEventListener('click',function(){if(open)hide(true);else show(b)})});
shut.addEventListener('click',function(){hide(true)});
// Escape closes this list and nothing behind it
addEventListener('keydown',function(e){if(e.key==='Escape'&&open){e.stopImmediatePropagation();e.preventDefault();hide(true)}},true);
// a row opens its card: the list goes first and the bell holds the keyboard, so the card gives it back there
addEventListener('click',function(e){if(!open)return;if(box.contains(e.target)){if(e.target.closest('[data-card]'))hide(true);return}
if(!bells.some(function(b){return b.contains(e.target)}))hide(false)},true);
addEventListener('storage',function(e){if(e.key===KEY)changed()});
window.officeAlerts={list:list,markSeen:markSeen,onChange:function(f){subs.push(f)}};
window.officeTake=take;
addEventListener('officepages',draw);
draw();
if(window.officeEvents)take(window.officeEvents);
})();
