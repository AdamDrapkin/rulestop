// Search: one box over everything the office knows. What is found is put on the page as text, never as markup.
(function(){
var KEY='';try{KEY=sessionStorage.getItem('office-key')||''}catch(e){}
var KINDS={agent:'Agent',work:'Work',planned:'Planned',question:'Question',rule:'Rule',decision:'Decision',spend:'Spending',refusal:'Stopped by a rule',record:'Your record'};
var unmark=function(){},root=null,input,said,list,more,none,from=null,covered=[],timer=null,turn=0,asked='',hits=[],total=0;
function el(tag,at,kids){var e=document.createElement(tag);for(var k in at||{})e.setAttribute(k,at[k]);[].concat(kids||[]).forEach(function(c){if(c!==null&&c!==undefined)e.append(c)});return e}
function day(ms){return typeof ms==='number'?new Date(ms).toLocaleDateString(undefined,{day:'numeric',month:'short',year:'numeric'}):'No date'}
var css=el('link',{rel:'stylesheet',href:'/search.css'});document.head.append(css);

// what was looked for, in words, so that "nothing" says what it is nothing of
function looked(s,q){
  s=s||{};var out='for \u201c'+q+'\u201d',d=s.date;
  if(d)out+=', read as the date '+d;
  var kinds=Array.isArray(s.kinds)?s.kinds:Object.keys(s.kinds||{});
  return out+(typeof s.count==='number'?' in '+s.count+(s.count===1?' thing':' things'):'')+(kinds.length?' ('+kinds.map(function(k){return (KINDS[k]||k).toLowerCase()}).join(', ')+')':'')}
function row(h){
  var meta=[day(h.date),KINDS[h.kind]||h.kind,h.who].filter(Boolean).join(' \u00b7 ');
  var b=el('button',{type:'button',class:'find-hit'},[el('span',{class:'find-title'},String(h.title||'')),h.line&&h.line!==h.title?el('span',{class:'find-line'},String(h.line)):null,el('span',{class:'find-meta'},meta)]);
  b.addEventListener('click',function(){go(h)});
  return el('li',{},b)}
function clear(){hits=[];total=0;list.replaceChildren();more.hidden=true;none.hidden=true;said.textContent=''}
function ask(add){
  var q=input.value.trim(),mine=++turn;clearTimeout(timer);
  if(!q){asked='';clear();return Promise.resolve()}
  return officeFetch('/search.json?q='+encodeURIComponent(q)+(add?'&from='+hits.length:''),{cache:'no-store',headers:{'x-office-key':KEY}})
    .then(function(r){return r.ok?r.json():r.text().then(function(t){throw new Error(t)})})
    .then(function(got){
      if(mine!==turn)return;
      if(!add){clear();asked=q}
      var first=hits.length;hits=hits.concat(got.hits);total=got.total;
      got.hits.forEach(function(h){list.append(row(h))});
      more.hidden=hits.length>=total||!got.hits.length;
      none.hidden=!!total||!!(got.near&&got.near.length);
      if(!total)none.textContent='Nothing found. Looked '+looked(got.searched,q)+'.';
      var near=got.near||[];
      if(!add&&near.length){list.append(el('li',{class:'find-near'},'Nothing holds every word. These hold part of the question and may not answer it:'));near.forEach(function(h){list.append(row(h))})}
      said.textContent=total?total+(total===1?' result':' results')+(hits.length<total?', '+hits.length+' shown':''):near.length?'No exact result, '+near.length+' close':'No results';
      if(add){var b=list.querySelectorAll('.find-hit')[first];if(b)b.focus()}})
    .catch(function(e){if(mine!==turn)return;clear();asked='';said.textContent=e.message&&e.message.length<200&&!/fetch/i.test(e.message)?e.message:'The office is not answering.'})}

function build(){
  input=el('input',{type:'search',id:'find-q',autocomplete:'off',maxlength:'200',spellcheck:'false',enterkeyhint:'search'});
  said=el('p',{class:'find-said',role:'status','aria-live':'polite'});
  none=el('p',{class:'find-none'});list=el('ul',{'aria-label':'Results'});
  more=el('button',{type:'button',class:'find-more'},'Show more');
  var shutB=el('button',{type:'button',class:'find-x'},'Close');
  var form=el('form',{class:'find-form',role:'search'},[el('label',{for:'find-q'},'Agents, work, rules, decisions, spending and your records'),input]);
  root=el('div',{id:'find',role:'dialog','aria-modal':'true','aria-labelledby':'find-h'},[
    el('header',{class:'find-head'},[el('h2',{id:'find-h'},'Search'),shutB]),form,said,el('div',{class:'find-body'},[none,list,more])]);
  root.hidden=true;document.body.append(root);clear();
  input.addEventListener('input',function(){clearTimeout(timer);turn++;timer=setTimeout(function(){ask()},150)});
  form.addEventListener('submit',function(e){e.preventDefault();var first=function(){var b=list.querySelector('.find-hit');if(b)b.focus()};
    if(input.value.trim()===asked&&hits.length)first();else ask().then(first)});
  more.addEventListener('click',function(){ask(true)});
  shutB.addEventListener('click',function(){shut(true)});
  root.addEventListener('keydown',function(e){
    // the office's and the dashboard's own keys are not this box's
    e.stopPropagation();
    if(e.key==='Escape'){e.preventDefault();shut(true);return}
    var all=[].slice.call(list.querySelectorAll('.find-hit')),i=all.indexOf(document.activeElement);
    if(e.key==='ArrowDown'&&(document.activeElement===input||i>=0)){e.preventDefault();var n=all[i+1];if(n)n.focus();return}
    if(e.key==='ArrowUp'&&i>=0){e.preventDefault();(i?all[i-1]:input).focus();return}
    if(e.key!=='Tab')return;
    var f=[].filter.call(root.querySelectorAll('button,input'),function(x){return x.offsetParent!==null}),at=f.indexOf(document.activeElement);
    e.preventDefault();var to=e.shiftKey?(at<=0?f.length-1:at-1):(at+1)%f.length;if(f[to])f[to].focus()})}
function dashboard(){var r=document.getElementById('rec');return r&&!r.hidden?r:null}
function show(){
  var back=document.activeElement;
  if(dashboard()){document.getElementById('rec-x').click();back=document.activeElement}
  if(!root)build();if(!root.hidden){input.focus();return}
  from=back;root.hidden=false;root.inert=false;
  covered=[].filter.call(document.body.children,function(x){return x!==root&&!x.inert&&x.tagName!=='SCRIPT'});covered.forEach(function(x){x.inert=true});
  input.focus();input.select();if(input.value.trim())ask()}
function shut(back){
  if(!root||root.hidden)return;
  root.hidden=true;clearTimeout(timer);turn++;covered.forEach(function(x){x.inert=false});covered=[];
  if(!back)return;
  if(from&&from.isConnected&&from!==document.body&&from.offsetParent!==null)from.focus();
  else{var t=[].filter.call(document.querySelectorAll('[data-search]'),function(x){return x.offsetParent!==null})[0];if(t)t.focus()}}

// Going to where a hit stands, by the page's own buttons and cards.
function until(test){return new Promise(function(ok){var n=0;(function again(){var got=test();if(got||++n>60)ok(got||null);else setTimeout(again,50)})()})}
function land(find){
  var x=find&&find();if(!x)return false;
  function mark(take){
    var to=x.querySelector('[data-row]')||x;if(!to.matches('button'))to.setAttribute('tabindex','-1');
    x.classList.add('find-here');if(take)to.focus({preventScroll:true})}
  unmark();mark(true);x.scrollIntoView({block:'center'});
  // the dashboard draws itself again when something arrives: find the place anew, and take the focus only if it fell to nothing
  var eye=new MutationObserver(function(){
    if(x.isConnected)return;var y=find();if(!y)return;x=y;mark(document.activeElement===document.body)});
  eye.observe(document.getElementById('rec'),{childList:true,subtree:true});
  var end=setTimeout(function(){unmark()},8000);
  // one place is marked at a time
  unmark=function(){unmark=function(){};clearTimeout(end);eye.disconnect();x.classList.remove('find-here')};
  return true}
function all(sel){return [].slice.call(document.querySelectorAll(sel))}
function onCard(ref){
  // the office opens a card for whatever carries its name; this carries it for one press
  // an agent at work more than once has one card for each, named after it and the job
  var pop=document.getElementById('pop'),tries=[ref,'p:'+ref].concat(all('[data-card^="p:'+CSS.escape(ref)+'#"]').map(function(x){return x.dataset.card}));
  for(var i=0;i<tries.length;i++){
    var was=pop.hidden?null:pop.innerHTML,b=el('button',{type:'button','data-card':tries[i],hidden:''});document.body.append(b);b.click();b.remove();
    if(!pop.hidden&&pop.innerHTML!==was){var f=pop.querySelector('button,[tabindex]');if(f)f.focus();else{pop.setAttribute('tabindex','-1');pop.focus()}return true}}
  return false}
function onDashboard(view,ref){
  var b=all('[data-records]').filter(function(x){return x.offsetParent!==null})[0]||document.querySelector('[data-records]');if(!b)return Promise.resolve(false);
  b.click();
  var part=ref.split('/')[0],entry=ref.split('/')[1];
  // a line says where it is written as "file, line 4"; the search says "file:4", the file alone, or a tool's name
  var said=ref.replace(/:(\d+)$/,', line $1');
  function source(){var lines=all('#rec .work-card'+(view?'[data-work="'+CSS.escape(view)+'"]':'')+' li');
    return view==='spend'?lines.filter(function(li){var t=li.querySelector('.rec-text');return t&&t.firstChild.textContent===ref})[0]:
      lines.map(function(li){return li.querySelector('.rec-src')}).filter(function(s){if(!s)return false;var w=s.dataset.src||s.textContent;return w===said||w.indexOf(ref+',')===0}).map(function(s){return s.closest('li')})[0]}
  function record(){var p=all('#rec [data-part]').filter(function(x){return x.matches('section')&&x.dataset.part===part})[0];if(!p)return null;
    if(!entry)return p;return [].filter.call(p.querySelectorAll('li[data-entry]'),function(x){return x.dataset.entry===entry})[0]||null}
  // without the line itself, the card that would hold it
  function work(){var s=source();if(s)return s;return all('#rec .work-card').filter(function(c){return c.dataset.work===view})[0]||null}
  return until(function(){return document.querySelector('#rec .rec-card, #rec .work-card, #rec .rec-start')}).then(function(){
    // a long card shows its first lines only: open the whole of the one that holds it
    if(entry&&!record()){var m=all('#rec [data-full]').filter(function(x){return x.dataset.full===part})[0];if(m)m.click()}
    if(view==='records')return until(record).then(function(){return land(record)});
    // the cards that fill themselves come a moment after the person's own
    return until(function(){return document.querySelector('#rec .work-card[data-work="'+CSS.escape(view)+'"]')}).then(function(){
      var w=all('#rec [data-full]').filter(function(x){return x.dataset.full==='work:'+view})[0];if(!source()&&w)w.click();
      return land(work)})})}
function go(h){
  var w=h.where||{},view=String(w.view||''),ref=String(w.ref||''),back=from;
  shut(false);unmark();
  var card=view==='agents'||view==='stopped';
  var done=card&&onCard(ref)?Promise.resolve(true):onDashboard(view,ref);
  done.then(function(ok){
    if(ok)return;
    if(dashboard())document.getElementById('rec-x').click();
    from=back;show();from=back;said.textContent='\u201c'+String(h.title||'')+'\u201d is not on the page right now.'+(ref?' It is written in '+ref+'.':'')})}

var top=document.querySelector('#top .right [data-records]'),low=document.querySelector('main > button[data-records]');
if(top)top.before(el('button',{type:'button',class:'btn','data-search':'','aria-keyshortcuts':'/'},'Search'));
if(low)low.before(el('button',{type:'button',class:'phone plain small','data-search':'','aria-keyshortcuts':'/'},'Search'));
document.addEventListener('click',function(e){if(e.target.closest('[data-search]'))show()});
document.addEventListener('keydown',function(e){
  if(e.key!=='/'||e.ctrlKey||e.metaKey||e.altKey||(e.target.closest&&e.target.closest('input,textarea,select,[contenteditable]')))return;
  e.preventDefault();show()});
})();
