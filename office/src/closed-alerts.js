// Under the bell: alerts on the phone while the page is closed. Off until switched on at the computer, then allowed on the phone.
(function(){
var box=document.getElementById('alerts');if(!box)return;
var SAYS='If you turn this on, each alert goes through the push service of Apple, Google or Mozilla, encrypted for that phone.';
var part=document.createElement('section'),V=null,mine='',said='';part.id='closed';part.setAttribute('aria-label','Alerts while the page is closed');
function call(body){var key=sessionStorage.getItem('office-key')||'';
return officeFetch(body?'/closed-alerts':'/closed-alerts.json',{method:body?'POST':'GET',cache:'no-store',headers:body?{'content-type':'application/json','x-office-key':key}:{'x-office-key':key},body:body&&JSON.stringify(body)})
.then(function(r){if(r.status===403&&!body)return lost();if(!r.ok)throw new Error(r.status);return r.json().then(function(v){V=v;return own().then(draw)})})}
// the key this page holds was taken back: nothing it showed still holds, and this browser gives up its address
function lost(){V=null;part.textContent='';part.appendChild(el('p','This page is no longer let in. This phone gets no alerts from here.'));if(!part.parentNode)box.appendChild(part);
if(can())navigator.serviceWorker.getRegistration('/closed-alerts/').then(function(r){return r&&r.pushManager.getSubscription()}).then(function(s){return s&&s.unsubscribe()}).catch(function(){})}
var when=function(t){return new Date(t).toLocaleString([],{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})};
var can=function(){return window.isSecureContext&&'serviceWorker' in navigator&&'PushManager' in window&&!!window.Notification};
var worker=function(){return navigator.serviceWorker.register('/push-worker.js',{scope:'/closed-alerts/'})};
// which entry in the list is this browser: the same short hash the office makes of the address
function own(){if(!can())return Promise.resolve();return navigator.serviceWorker.getRegistration('/closed-alerts/').then(function(r){return r&&r.pushManager.getSubscription()}).then(function(s){
if(!s){mine='';return}return crypto.subtle.digest('SHA-256',new TextEncoder().encode(s.endpoint)).then(function(h){mine=[].map.call(new Uint8Array(h),function(x){return (x<16?'0':'')+x.toString(16)}).join('').slice(0,16)})}).catch(function(){mine=''})}
var bytes=function(s){return Uint8Array.from(atob(s.replace(/-/g,'+').replace(/_/g,'/')),function(c){return c.charCodeAt(0)})};
function allow(){said='';
// asked first and at once: a phone only answers a question that comes straight from a press
Notification.requestPermission().then(function(p){if(p!=='granted'){said='This phone did not allow it. Allow notifications for this page in the phone’s settings.';return draw()}
return worker().then(function(r){var w=r.installing||r.waiting;return r.active||!w?r:new Promise(function(ok){w.addEventListener('statechange',function(){if(w.state==='activated')ok(r)})})})
.then(function(r){return r.pushManager.getSubscription().then(function(old){return old?old.unsubscribe():0}).then(function(){return r.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:bytes(V.publicKey)})})})
.then(function(s){return call({subscription:s.toJSON()})})}).catch(function(){said='That did not work on this phone.';call().catch(draw)})}
function el(tag,text){var e=document.createElement(tag);if(text)e.textContent=text;return e}
function press(text,go){var b=el('button',text);b.type='button';b.className='al-x';b.addEventListener('click',go);return b}
var send=function(body){return function(){said='';call(body).catch(function(){said='That could not be done.';draw()})}};
function draw(){if(!V)return;part.textContent='';part.appendChild(el('h3','While the page is closed'));
var p=function(t){part.appendChild(el('p',t))};
p(SAYS);
var at=V.can?'':'at your computer, ';
if(V.left){p('Off. No alert is sent. The list of phones could not be erased: check that the disk is not full and the office may write, then '+at+'press Turn off again. If you close the office first, the alerts come back on: press Turn off again after the next start.');if(V.can)part.appendChild(press('Turn off',send({on:false})))}
else if(V.unsure){p(V.empty?'Can\u2019t tell right now. The project folder is empty, so no alert is sent and the phones are kept. If you deleted .office yourself, '+at+'press Turn off.':'Can\u2019t tell right now. Until the office can read its files, no alert is sent and no phone is forgotten. If this stays, check that the disk is not full, or '+at+'press Turn off, switch alerts on again and add each phone again.');if(V.can)part.appendChild(press('Turn off',send({on:false})))}
else if(!V.on){if(V.can){p('Off.');part.appendChild(press('Turn on',send({on:true})))}else p('Off. Turn it on at your computer first.')}
else{p('On. The office program has to keep running on your computer.');
if(V.unsaved)p('A phone was taken off, but that could not be saved yet. No alert goes to it while the office is open. If you close the office first, '+at+'press Take off again.');
var here=V.phones.filter(function(x){return x.id===mine})[0];
if(V.phone){if(here)p(here.failing?'Alerts are not being sent to this phone: its push service has taken none since '+when(here.failing)+'.':here.sent?'This phone gets alerts. The last was sent '+when(here.sent)+'.':'This phone is set up. No alert has been sent to it yet.');else if(V.full)p('Five phones are the most. To add this one, press Take off next to one of them.');else if(!can())p('This browser cannot take them. The office must be open over https; on an iPhone, first add it to the Home Screen.');else part.appendChild(press('Allow on this phone',allow))}
else if(!V.phones.length)p('No phone yet. Open the office on your phone and allow it under Alerts.');
V.phones.forEach(function(x){var row=el('div');row.className='cl-phone';row.appendChild(el('span',x.name+(x.id===mine?' (this one)':'')+', added '+new Date(x.since).toLocaleDateString([],{month:'short',day:'numeric'})+(x.failing?'. Not sent since '+when(x.failing):x.sent?'. Last sent '+when(x.sent):'')));row.appendChild(press('Take off',send({take:x.id})));part.appendChild(row)});
if(V.can){var l=el('label'),c=el('input');c.type='checkbox';c.checked=V.more;c.addEventListener('change',function(){send({more:c.checked})()});l.appendChild(c);l.appendChild(el('span','Say what waits. It then shows on the locked screen.'));part.appendChild(l);
part.appendChild(press('Turn off',send({on:false})))}}
if(said)p(said);
if(!part.parentNode)box.appendChild(part)}
[].forEach.call(document.querySelectorAll('#bell,#bell2'),function(b){b.addEventListener('click',function(){if(!box.hidden)call().catch(function(){})})});
})();
