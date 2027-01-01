// Writing to Alfred, and his Yes or No questions. Shown only when the person has switched writing on. Every word from the
// file is set as text.
(function(){
var btn=document.getElementById('write'),box=document.getElementById('notes-box');
if(!btn||!box)return;
var data=null,open=false,drawn=null,why='';
function el(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e}
function when(iso){var d=new Date(iso),t=d.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit',hour12:false});return d.toDateString()===new Date().toDateString()?t:d.toLocaleDateString([],{month:'short',day:'numeric'})+', '+t}
function read(x){return x.readAt?'Your Claude has read it at '+when(x.readAt)+'.':x.handedAt?'Handed to your chat at '+when(x.handedAt)+'.':data.looking?'Waiting. A chat is looking.':'Waiting. No chat is looking. Type /office in your chat and it reads what is waiting.'}
var head=el('div','nt-head'),shut=el('button','nt-x','Close'),cards=el('div'),form=el('form'),text=el('textarea'),send=el('button','nt-send','Send'),said=el('p','nt-why'),sent=el('div');
shut.type='button';head.appendChild(el('h2','','Write to Alfred'));head.appendChild(shut);
text.rows=3;text.setAttribute('aria-label','Your message to your Claude');text.placeholder='A note for your Claude';send.type='submit';said.setAttribute('role','alert');
form.appendChild(text);form.appendChild(send);
[head,cards,form,el('p','nt-small','A note or an answer never approves a permission or a check.'),el('p','nt-small','A waiting chat wakes every nine minutes and uses your plan. To stop it, tell it to stop waiting, or switch writing off.'),said,sent].forEach(function(e){box.appendChild(e)});
box.setAttribute('role','dialog');box.setAttribute('aria-label','Write to Alfred');btn.setAttribute('aria-expanded','false');
function waiting(c){return !c.answer&&Date.parse(c.until)>Date.now()+skew}
var skew=0;
function draw(){
if(!data||!data.on){btn.hidden=true;hide(false);return}
btn.hidden=false;var n=data.cards.filter(waiting).length;btn.textContent=n?'Write ('+n+')':'Write';
var key=JSON.stringify([data.messages,data.cards,data.cards.map(waiting),data.cant,why,data.looking]);if(!open||key===drawn)return;drawn=key;
said.textContent=why||data.cant||'';cards.textContent='';sent.textContent='';
data.cards.slice().reverse().forEach(function(c){var d=el('section','nt-card');d.appendChild(el('h3','','Question '+c.n+', asked '+when(c.askedAt)));d.appendChild(el('p','nt-q',c.q));
if(waiting(c)){var row=el('div','nt-row');['yes','no'].forEach(function(a){var b=el('button','nt-'+a,a==='yes'?'Yes':'No');b.type='button';b.addEventListener('click',function(){post({a:'answer',n:c.n,id:c.id,answer:a})});row.appendChild(b)});d.appendChild(row);d.appendChild(el('p','nt-small','Open until '+when(c.until)+'.'))}
else d.appendChild(el('p','nt-small',c.answer?'You answered '+(c.answer==='yes'?'Yes':'No')+' at '+when(c.at)+'. '+read(c):'Closed without an answer at '+when(c.until)+'.'));
cards.appendChild(d)});
data.messages.slice().reverse().forEach(function(m){var d=el('section','nt-msg');d.appendChild(el('p','nt-q',m.text));d.appendChild(el('p','nt-small','Sent '+when(m.at)+(m.device?' from the '+m.device:'')+'. '+read(m)));sent.appendChild(d)})}
function key(){try{return sessionStorage.getItem('office-key')||''}catch(e){return ''}}
function got(j){if(!j||typeof j.on!=='boolean')return;data=j;if(j.now)skew=j.now-Date.now();if(j.most)text.maxLength=j.most;draw()}
function load(){if(!key())return;officeFetch('/notes.json',{cache:'no-store',headers:{'x-office-key':key()}}).then(function(r){return r.ok?r.json():null}).then(got).catch(function(){})}
var press=null;
function newPress(){return Array.prototype.map.call(crypto.getRandomValues(new Uint8Array(16)),function(x){return (x<16?'0':'')+x.toString(16)}).join('')}
function limit(){var stop=new AbortController(),timer=setTimeout(function(){stop.abort()},window.OFFICE_SEND_MS||10000);return{signal:stop.signal,done:function(){clearTimeout(timer)}}}
// the answer to a send was lost, so the list is asked what the office holds: nothing is claimed that was not seen
function lost(b){var t=limit();
return officeFetch('/notes.json',{signal:t.signal,cache:'no-store',headers:{'x-office-key':key()}}).then(function(r){if(!r.ok)throw new Error('no list');return r.json()}).then(function(j){
var there=b.a==='say'?j.messages.some(function(m){return m.press===b.press}):j.cards.some(function(c){return c.id===b.id&&c.answer===b.answer});
if(there&&b.a==='say'){if(text.value===b.text)text.value='';press=null}
why=there?'It was sent: the office holds it. Only its answer did not come back.':'The list does not show it, so it seems it did not get through. Your words are kept here. Pressing again will not send it twice.';drawn=null;got(j);draw()
}).catch(function(){why="Can't tell whether it got through: the office does not answer. Your words are kept here. Pressing again will not send it twice.";drawn=null;draw()}).then(t.done)}
function post(b){send.disabled=true;why='';var t=limit();
officeFetch('/notes',{signal:t.signal,method:'POST',headers:{'x-office-key':key(),'content-type':'application/json'},body:JSON.stringify(b)}).then(function(r){
if(r.ok)return r.json().then(function(j){if(b.a==='say'){if(text.value===b.text)text.value='';press=null}drawn=null;got(j)});
return r.text().then(function(words){why=words;drawn=null;load();draw()})}).catch(function(){return lost(b)}).then(function(){t.done();send.disabled=false})}
form.addEventListener('submit',function(e){e.preventDefault();if(!text.value.trim())return;if(!press||press.text!==text.value)press={text:text.value,id:newPress()};post({a:'say',text:text.value,press:press.id})});
function show(){open=true;drawn=null;why='';box.hidden=false;btn.setAttribute('aria-expanded','true');draw();load()}
function hide(back){if(!open)return;open=false;box.hidden=true;btn.setAttribute('aria-expanded','false');if(back)btn.focus()}
btn.addEventListener('click',function(){if(open)hide(true);else show()});
shut.addEventListener('click',function(){hide(true)});
addEventListener('keydown',function(e){if(e.key==='Escape'&&open){e.stopImmediatePropagation();e.preventDefault();hide(true)}},true);
addEventListener('click',function(e){if(open&&e.target.isConnected&&!box.contains(e.target)&&!btn.contains(e.target))hide(false)},true);
load();setInterval(function(){if(!document.hidden){load();draw()}},5000);
})();
