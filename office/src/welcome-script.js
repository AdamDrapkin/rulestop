(function(){
// Alfred's card. Everything shown comes from /welcome/state; every press is one post to /welcome/do.
var KEY='',km=location.hash.match(/^#k=([0-9a-f]+)$/);try{if(km)sessionStorage.setItem('office-key',km[1]);KEY=sessionStorage.getItem('office-key')||''}catch(e){KEY=km?km[1]:''}if(km)history.replaceState(null,'',location.pathname);
// a room shared by very many is told by a few names and a number
function short(l){return l.length>10?l.slice(0,8).join(', ')+' and '+(l.length-8)+' more':l.join(', ')}
var $=function(s){return document.querySelector(s)},V=null,local={},drawn='',floorKey='',stage='';
function esc(t){return String(t).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function btn(a,t,go){return '<button type="button" data-a="'+a+'" data-k="'+a+'"'+(go?' class="go"':'')+'>'+t+'</button>'}
function options(list,sel){return list.map(function(o){return '<option value="'+esc(o[0])+'"'+(String(o[0])===String(sel)?' selected':'')+'>'+esc(o[1])+'</option>'}).join('')}
var HOWTO='<details><summary>How one agent is made</summary><p>Make a file called .claude/agents/bookkeeper.md in your project with this in it:</p><pre>---\nname: bookkeeper\ndescription: Keeps the invoices and says what is unpaid\n---\nYou keep the books. Ask before you change a file.</pre></details>';
function fold(k,t,h,long){local.open=local.open||{};return '<details'+(local.open[k]?' open':'')+'><summary data-fold="'+k+'" data-k="f'+k+'">'+t+'</summary><div'+(long?' class="long"':'')+'>'+h+'</div></details>'}
function step(){var s=V.step,n={hello:1,ask:2,work:3,see:4,team:5,office:6,done:7}[s],h='',say='';
if(s==='hello'){say='Good day. I am Alfred. Nothing has been read yet.';h='<p>I will lead you from here. It takes a few minutes, and you can stop at any point and go on later.</p>'+btn('next','Continue',1)}
else if(s==='ask'){
  if(local.no){say='Very well. I have read nothing.';h='<p>When you would like to go on, type <b>/office</b> in Claude Code, or press here.</p>'+btn('back','Go back',1)}
  else{say='May I look around your project? If you have agents, I will find them. If not, we start fresh.';h='<p>'+esc(V.short||'')+'</p>';
    if(V.comes)h+='<h2>Your yes also turns these on</h2><p>This project\'s .office folder asks for them. If you did not set them, say No and delete that folder.</p><ul class="plain">'+V.comes.map(function(x){return '<li>'+esc(x)+'</li>'}).join('')+'</ul>';
    if(local.files){var f=local.files,li=function(x){return '<li>'+esc(x)+'</li>'};h+='<h2>The files</h2>'+(f.shown.length?'<ul class="plain">'+f.shown.map(li).join('')+'</ul>':'<p>No agent files in this project or your home folder.</p>')+(f.more>0?'<p>And '+f.more+' more.</p>':'')+(f.also.length?'<ul class="plain">'+f.also.map(li).join('')+'</ul>':'')}
    h+='<div>'+(V.short?btn('yes','Yes',1):'')+(local.files?'':btn('files','Show me the files first'))+btn('no','No')+'</div>'+fold('exact','What exactly?',V.promise||'',1)}}
else if(s==='work'){say='What are you working on?';
  h='<form data-form="work"><label>In your own words<input data-k="work" id="work" maxlength="200" autocomplete="off" placeholder="I fix pipes and boilers"></label><button class="go" data-k="go">Continue</button>'+btn('skipwork','Skip')+'</form>'+fold('trades','Or pick the closest',V.trades.map(function(t){return '<button type="button" data-trade="'+esc(t[0])+'" data-k="t'+esc(t[0])+'">'+esc(t[1])+'</button>'}).join(''))}
else if(s==='see'){say='What do you want to see at a glance?';
  var all=cards();h='<p>I suggest '+esc(all.filter(function(c){return c.on}).map(function(c){return c.name}).join(', ')||'none yet')+'.</p><div>'+btn('see','Put these on my dashboard',1)+btn('skipsee','Skip')+'</div>';h+=fold('cards','Change','<p>Each card starts empty, and shows only what you put on it.</p><ul>'+all.map(function(c,i){return '<li><label class="tick"><input type="checkbox" data-card-at="'+i+'" data-k="c'+i+'"'+(c.on?' checked':'')+'> '+esc(c.name)+'</label></li>'}).join('')+'</ul>'+
  '<form data-form="own"><label>A card of your own<input data-k="own" id="own" maxlength="40" autocomplete="off"></label><label>What it holds<select id="ownkind" data-k="ownkind">'+options(V.kinds,local.ownkind||'list')+'</select></label><button data-k="addown">Add it to the list</button></form>',1)}
else if(s==='team'){
  var ours=local.ours,li=function(x){return '<li>'+x+'</li>'};
  // the folder stands once above the list, so that each agent takes little room on a phone
  var base=function(f){return f.split(/[\\/]/).pop()},into=function(t,list){return list.length?'<p>'+t+' '+esc(list[0].file.slice(0,-base(list[0].file).length-1))+'</p>':''},who=function(a){return '<b>'+esc(a.name)+'</b>, '+esc(a.role)+' · '+esc(base(a.file))};
  if(V.complete){say='Your office is complete.';var c=V.complete;h=into('Written into',c.written)+'<ul class="plain">'+c.written.map(function(a){return li(who(a))}).join('')+c.left.map(function(a){return li('<b>'+esc(a.name)+'</b> was left out: '+esc(a.why)+'.')}).join('')+'</ul>'+
    '<p>Rename one: change the <b>name:</b> line in its file. That line is what the office and Claude Code call it; the file itself keeps the name shown above. Renaming it there loses that agent’s room and look: the office picks both afresh.</p>'+
    '<p>'+(c.lead==='named'?'Your main assistant, the chat you type in, is now <b>Nash</b> in the office. It is no file.':c.lead==='back'?'Your main assistant has its plain name and look again.':c.lead==='kept'?'Your main assistant has its plain name again. The look you gave it stays.':c.lead==='already'?'Your main assistant is already <b>Nash</b> in the office.':'You had already named or drawn your main assistant, so I left it as it was.')+'</p>'+(V.ourLead?btn('plain-lead','Give it back its plain name and look'):'')+
    '<p>Redraw one: open the office, then <b>Change a look</b>. Delete one: delete its file.</p>'+
    '<p>Claude Code notices new agent files within a few seconds, so no new session is needed. If it cannot find one by name, start a new session.</p>'+btn('open','Open the office',1)}
  else if(ours){say=ours.why||!ours.write.length?'I have written nothing.':'These are the files I would write. Nothing is written yet.';
    h=(ours.why?'<p>'+esc(ours.why)+'</p>':'')+into('These go into',ours.write||[])+'<ul class="plain">'+(ours.write||[]).map(function(a){return li(who(a)+'<br>'+esc(a.may))}).join('')+ours.left.map(function(a){return li('<b>'+esc(a.name)+'</b> is left out: '+esc(a.why)+'.')}).join('')+'</ul><div>'+((ours.write||[]).length?btn('oursput','Write these files',1):'')+btn('oursback','Not now')+'</div>'}
  else if(!V.agents.length){say='You have no agents yet, and that is perfectly fine.';h='<p>I can open the office with only your main assistant, the chat you type in. Agents take a desk as you make them.</p>'+HOWTO+btn('open','Open the office',1)+(V.canOurs?btn('ours','Put in our agents'):'')}
  else{say=V.sentence;var by=V.rooms.map(function(r){return [r.id,r.name]});
    var together=V.rooms.map(function(r){var who=V.agents.filter(function(a){return a.room===r.id}).map(function(a){return a.name});return who.length>1?'<li><b>'+esc(r.name)+'</b>: '+short(who.map(esc))+'</li>':''}).join('');
    h='<p>I have suggested a room for each team, with a look that fits the job.</p><div>'+btn('open','Yes, open the office',1)+(V.seated<V.agents.length?btn('seatall','Seat everyone'):'')+'</div>'+(V.canOurs&&V.agents.length<4?'<p>Only a few so far? We have eight ready-made ones. '+btn('ours','Put in our agents')+'</p>':'')+fold('rooms','Change',(together?'<p>Put together, because they do the same kind of work. To part one, choose another room for it below.</p><ul class="plain">'+together+'</ul>':'')+'<ul>'+V.agents.map(function(a){return '<li><b>'+esc(a.name)+'</b>'+(a.sits?'':' (listed, not seated)')+': '+esc(a.does||'no description')+'<label>Room<select data-move="'+esc(a.id)+'" data-k="m'+esc(a.id)+'" aria-label="Room for '+esc(a.name)+'">'+options(by,a.room)+'</select></label></li>'}).join('')+'</ul>',1)}}
else if(s==='office'){var on=V.running.length;say=on?'These are your agents, at work now.':V.listening?'Everyone is in, and it is quiet. Want to see one start?':'Everyone is in, and it is quiet.';
  h=on?'<ul class="plain">'+V.running.map(function(x){return '<li>'+esc(x)+'</li>'}).join('')+'</ul>':V.listening?'<p>One small job that only reads. Nothing is changed.</p>':'';
  h+='<p>In the office, anyone with no work stays at their desk for the first 10 minutes, then the chair is left empty.</p>';
  h+='<div>'+(V.listening?btn('job','Yes, show me'):'')+btn('done','Go to my office',1)+(V.ourLead?btn('plain-lead','Plain main assistant again'):'')+'</div>';
  if(V.agents.length){if(!V.agents.some(function(a){return a.id===local.who}))local.who=V.agents[0].id;
    var parts=Object.keys(V.parts),p=local.part||'cloth';
    h+=fold('looks','Change a look','<label>Who<select id="who" data-k="who">'+options(V.agents.map(function(a){return [a.id,a.name]}),local.who)+'</select></label>'+
    '<form><label>In your own words<input id="words" data-k="words" maxlength="500" autocomplete="off" placeholder="A green cardigan and glasses"></label>'+(V.listening?'<button data-k="send">Ask Claude</button>':'')+btn('surprise','Surprise me')+(V.listening?btn('claude','Claude decides'):'')+'</form>'+
    '<details'+(local.hand?' open':'')+'><summary data-k="hand">Choose from the lists yourself</summary><label>Part<select id="part" data-k="part">'+options(parts.map(function(x){return [x,x]}),p)+'</select></label><label>Set it to<select id="value" data-k="value"><option value="">Choose one</option>'+options(V.parts[p].map(function(x){return [x,x===true?'yes':x===false?'no':x]}))+'</select></label></details>',1)}
  h+=V.listening?'':'<p>No Claude session is listening'+(V.agents.length?', so sentences cannot be passed on. The lists still work.':'. To have one listen, type /office in Claude Code.')+'</p>'}
else{say='Your office is open.';h='<div>'+btn('gooffice','Go to my office',1)+btn('again','Run the welcome again')+'</div>'}
var note=V.note?'<div class="note" role="status">'+esc(V.note.text)+(V.note.keep?'<div>'+btn('keep','Yes, keep')+btn('change','Change')+btn('another','Surprise me')+btn('takeback','Undo')+'</div>':'')+'</div>':'';
return {n:n,say:say,h:note+h}}
// the cards suggested, with the person's ticks and their own
function cards(){local.ticks=local.ticks||{};return V.suggest.cards.concat(local.own||[]).map(function(c){return {name:c.name,kind:c.kind,on:c.name in local.ticks?local.ticks[c.name]:c.on}})}
function point(){var p=$('#ptr'),b=$('#box .go');p.toggleAttribute('hidden',!b);if(b){var r=b.getBoundingClientRect();p.style.left=r.right+scrollX-10+'px';p.style.top=r.bottom+scrollY-10+'px'}}
// the owner's own figure: asked at the end of the welcome, and open again from the office (#you). Each press is kept at once.
var figureOf=null,pick=null,youDrawn='',youOpen=location.hash==='#you',START={man:'crop',woman:'long',neither:'swept'};
import('/owner-figure.mjs').then(function(m){figureOf=m.ownerFigure;if(V)drawYou()});
function words(k,x){var n={skin:'Skin',hair:'Hair colour',shirt:'Clothes colour'}[k];return n?n+' '+(V.youParts[k].indexOf(x)+1):x}
function drawYou(){var q=$('#youq'),show=!!figureOf&&(youOpen||(V.step==='office'&&!V.you.answered));q.hidden=!show;if(!show){q.innerHTML=youDrawn='';return}
pick=V.you.look||pick;var at=V.you.look,h='<h2>And you?</h2><p>You ride the lift in the big buildings. How should you look there? It stays on this computer.</p><div>'+['man','woman','neither'].map(function(x){return '<button type="button" data-body="'+x+'" data-k="y'+x+'" aria-pressed="'+(!!at&&at.body===x)+'">'+x.charAt(0).toUpperCase()+x.slice(1)+'</button>'}).join('')+'<button type="button" data-you="skip" data-k="yskip">'+(V.you.answered?'Plain figure':'Skip')+'</button></div>'+
  '<svg class="youfig" viewBox="-20 -86 40 90" role="img" aria-label="'+(at?'Your figure':'A plain figure')+'"><defs>'+$('.fig defs').innerHTML+'</defs>'+figureOf(at)+'</svg>';
if(at){h+=['skin','hair','shirt'].map(function(k){return '<fieldset><legend>'+{skin:'Skin',hair:'Hair colour',shirt:'Clothes colour'}[k]+'</legend><div class="sw">'+V.youParts[k].map(function(x){return '<button type="button" data-part="'+k+'" data-v="'+x+'" data-k="y'+k+x+'" style="background:'+x+'" aria-label="'+words(k,x)+'" aria-pressed="'+(at[k]===x)+'"></button>'}).join('')+'</div></fieldset>'}).join('')+
  ['style','cloth'].map(function(k){return '<label>'+(k==='style'?'Hair':'Clothes')+'<select data-part="'+k+'" data-k="y'+k+'">'+options(V.youParts[k].map(function(x){return [x,x]}),at[k])+'</select></label>'}).join('')}
if(V.you.answered)h+='<button type="button" data-you="ok" data-k="yok" class="go">That is me</button>';
if(h===youDrawn)return;var a=document.activeElement,k=a&&q.contains(a)?a.getAttribute('data-k'):null;q.innerHTML=youDrawn=h;if(k){var n=q.querySelector('[data-k="'+k+'"]');if(n)n.focus({preventScroll:true})}}
function keepYou(o){pick=o;youOpen=true;send(Object.assign({a:'you'},o))}
function pressYou(e){var b=e.target.closest('#youq button');if(!b)return false;var p=b.dataset;
if(p.body){var P=V.youParts,o=Object.assign({skin:P.skin[1],hair:P.hair[1],cloth:P.cloth[0],shirt:P.shirt[1]},pick||{});if(!pick||o.style===START[pick.body])o.style=START[p.body];o.body=p.body;keepYou(o)}
else if(p.part)keepYou(Object.assign({},pick,JSON.parse('{"'+p.part+'":"'+p.v+'"}')));
else{youOpen=false;if(location.hash==='#you'){(p.you==='skip'?send({a:'you',skip:true}):Promise.resolve()).then(goOffice);return true}if(p.you==='skip'){pick=null;send({a:'you',skip:true})}else draw()}
return true}
function draw(){if(!V)return;drawYou();var x=step();if(local.late===V.step)x.say='Our files are written already, from another tab.';if(window.skyStep)window.skyStep(V.step);if(window.brandStep)window.brandStep(V.step);$('#count').textContent='Step '+x.n+' of 7, only on this computer';if($('#speech').textContent!==x.say)$('#speech').textContent=x.say;
var F=V.floor||V.ground;if(F&&F.key!==floorKey){var came=F.key!=='empty'&&!matchMedia('(prefers-reduced-motion:reduce)').matches;floorKey=F.key;$('#floorcss').textContent=F.css;$('#office').innerHTML=F.svg;[].forEach.call($('#office').querySelectorAll('[tabindex]'),function(e){e.removeAttribute('tabindex');e.removeAttribute('role')});if(window.welcomePaint)window.welcomePaint();
  // the people come in to their desks one after another
  if(came)[].forEach.call($('#office').querySelectorAll('[data-agent-id]:not([data-agent-id=":main"])'),function(e,i){e.animate([{opacity:0},{opacity:1}],{delay:200+i*160,duration:400,fill:'backwards'})})}
if(youOpen)$('#youfold').open=true;
var now=V.step+(local.no?'no':'');
if(x.h!==drawn||now!==stage){var a=document.activeElement,k=a&&$('#box').contains(a)?a.getAttribute('data-k'):null,typed={};[].forEach.call($('#box').querySelectorAll('input[id]'),function(e){typed[e.id]=e.value});drawn=x.h;$('#box').innerHTML=x.h;for(var id in typed)if($('#'+id))$('#'+id).value=typed[id];
  var moved=!!stage&&now!==stage;stage=now;
  var n=k&&!moved?[].filter.call($('#box').querySelectorAll('[data-k]'),function(e){return e.getAttribute('data-k')===k})[0]:null;if(!n&&(moved||k))n=$('#box .go');if(n)n.focus({preventScroll:!moved})}
point()}
function call(url,body){return officeFetch(url,{method:body?'POST':'GET',cache:'no-store',headers:body?{'content-type':'application/json','x-office-key':KEY}:{'x-office-key':KEY},body:body&&JSON.stringify(body)}).then(function(r){if(r.status===403)$('#speech').textContent='Open this page with the address shown where it was started.';return r.ok?r.json():null}).catch(function(){return null})}
function load(){return call('/welcome/state').then(function(d){if(d){V=d;draw()}})}
function send(b){return call('/welcome/do',b).then(function(d){if(d){if(d.files)local.files=d.files;if(d.ours)local.ours=d.ours;V=d.view;draw()}return d})}
function office(){try{localStorage.setItem('office-tour','start')}catch(e){}var go=function(){var kept=false;try{kept=sessionStorage.getItem('office-key')===KEY}catch(e){}location.href=kept?'/':'/#k='+KEY};if(matchMedia('(prefers-reduced-motion:reduce)').matches)return go();document.body.classList.add('leaving');setTimeout(go,450)}
// whoever serves the next page can read this tab's key, so the office is asked before the tab goes there
function goOffice(){call('/welcome/state').then(function(d){if(d)office();else $('#speech').textContent='The office is not answering. Open it again, then press the button once more.'})}
document.addEventListener('click',function(e){if(pressYou(e))return;var sm=e.target.closest('summary');if(sm&&sm.dataset.fold){local.open[sm.dataset.fold]=!sm.parentNode.open}else if(sm&&sm.dataset.k==='hand')local.hand=!sm.parentNode.open;var t=e.target.closest('[data-trade]');if(t){send({a:'work',kind:t.getAttribute('data-trade'),work:$('#work').value});return}
var b=e.target.closest('[data-a]');if(!b)return;e.preventDefault();var a=b.getAttribute('data-a');
if(a==='back'){local.no=false;draw();return}
if(a==='no'){local.no=true;local.files=null}
if(a==='ours'){send({a:'ours-show'});return}
if(a==='oursput'){var names=local.ours.write.map(function(x){return x.key});send({a:'ours-put',names:names}).then(function(d){if(d){if(!d.ours){local.ours=null;if(d.view.step!=='team')local.late=d.view.step;draw()}return}
// refused: the office has moved on in another tab, so the card shows where it stands
local.ours=null;call('/welcome/state').then(function(v){if(v){V=v;draw()}})});return}
if(a==='oursback'){local.ours=null;draw();return}
if(a==='skipwork'){send({a:'work'});return}
if(a==='skipsee'){send({a:'see'});return}
if(a==='see'){send({a:'see',cards:cards().filter(function(c){return c.on})});return}
if(a==='done'){send({a:'done'}).then(function(d){if(d)goOffice()});return}
if(a==='gooffice'){goOffice();return}
if(a==='seatall'){send({a:'seat',all:true});return}
if(a==='change'){send({a:'keep'}).then(function(){var w=$('#words');if(w)w.focus()});return}
if(a==='another'){send({a:'surprise',agent:V.note.agent});return}
send({a:a,agent:local.who})});
document.addEventListener('change',function(e){var t=e.target;
if(t.closest('#youq')){var o=Object.assign({},pick);o[t.dataset.part]=t.value;keepYou(o);return}
if(t.dataset.cardAt!==undefined){local.ticks[cards()[+t.dataset.cardAt].name]=t.checked;return}
if(t.id==='ownkind'){local.ownkind=t.value;return}
if(t.dataset.move)send({a:'move',agent:t.dataset.move,room:t.value});
else if(t.id==='who')local.who=t.value;
else if(t.id==='part'){local.part=t.value;draw()}
else if(t.id==='value'&&t.value)send({a:'part',agent:local.who,part:local.part||'cloth',value:t.value})});
document.addEventListener('submit',function(e){e.preventDefault();var form=e.target.getAttribute('data-form');
if(form==='work'){send({a:'work',work:$('#work').value});return}
if(form==='own'){var name=$('#own').value.trim();if(name&&!cards().some(function(c){return c.name.toLowerCase()===name.toLowerCase()})){local.own=(local.own||[]).concat({name:name,kind:$('#ownkind').value,on:true});$('#own').value='';draw()}return}
var w=$('#words');if(w&&w.value.trim()){var words=w.value;send({a:'say',agent:local.who,words:words}).then(function(d){var n=d&&d.view.note,now=$('#words');if(n&&n.text==='I have passed that to Claude.'&&now&&now.value===words)now.value=''})}});
addEventListener('resize',point);addEventListener('scroll',point);
// the reading waits while a list is being chosen from, so that it is not drawn over
load();setInterval(function(){var a=document.activeElement;if(a&&a.tagName==='SELECT')return;load()},1000)})();
