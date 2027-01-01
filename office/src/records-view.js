// Dashboard: all records over the whole office, one part at a time, chosen from the list at the side. Everything read is put on the page as text, never as markup.
(function(){
var KEY='';try{KEY=sessionStorage.getItem('office-key')||''}catch(e){}
var root=null,body=null,note=null,undo=null,D=null,W=null,drawn='',from=null,timer=null,hidden=[];
function el(tag,at,kids){var e=document.createElement(tag);for(var k in at||{})if(at[k]!==undefined&&at[k]!==false)e.setAttribute(k,at[k]===true?'':at[k]);[].concat(kids||[]).forEach(function(c){if(c!==null&&c!==undefined&&c!==false)e.append(c)});return e}
function button(text,at){return el('button',Object.assign({type:'button'},at),text)}
function say(text,back){note.textContent=text;undo.hidden=!back}
function call(body_){return officeFetch(body_?'/records':'/records.json',{method:body_?'POST':'GET',cache:'no-store',headers:body_?{'content-type':'application/json','x-office-key':KEY}:{'x-office-key':KEY},body:body_&&JSON.stringify(body_)}).then(function(r){return r.text().then(function(t){var j=null;try{j=JSON.parse(t)}catch(e){}return {ok:r.ok,data:j,why:r.ok?'':t}})}).catch(function(){return {ok:false,why:'The office is not answering.'}})}
var EMPTY={figure:'No number yet. Type it below and it stands here large.',list:'Nothing on the list yet.',states:'Nothing to do yet. Add it below, tick it when done.',dates:'No days yet. Add a day and what happens then.'};
var opened=null,editing=null,drafts={},panel=null,yours=null,asking=null,full=null;
var FIRST=5;
function iso(n){var d=new Date();d.setDate(d.getDate()+(n||0));return new Date(d-d.getTimezoneOffset()*60000).toISOString().slice(0,10)}
function day(d){var o={weekday:'short',day:'numeric',month:'short'};if(d.slice(0,4)!==iso().slice(0,4))o.year='numeric';return new Date(d+'T00:00:00').toLocaleDateString(undefined,o)}
function whole(p,e){return p.kind==='figure'?e.value+(e.text?' '+e.text:''):e.text}
// how the newest figure moved since the one before it, in words; nothing when there is none, or the two are not alike
function moved(p){
  var a=p.entries[p.entries.length-2],b=p.entries[p.entries.length-1];if(!a)return '';
  function read(v){var t=v.replace(/,/g,'');return {n:Number(t.replace(/[$€£%]/g,'')),money:(t.match(/[$€£]/)||[''])[0],percent:/%$/.test(t),places:((t.match(/\.(\d+)/)||['',''])[1]).length}}
  var x=read(a.value),y=read(b.value);if(x.money!==y.money||x.percent!==y.percent)return '';
  var by=Number((y.n-x.n).toFixed(Math.max(x.places,y.places))),since=' since '+(a.on?day(a.on):'the one before');
  if(!by)return 'No change'+since;
  var much=Math.abs(by).toLocaleString('en-US',{minimumFractionDigits:y.money&&by%1?2:0,maximumFractionDigits:4});
  return (by>0?'Up ':'Down ')+y.money+much+(y.percent?(Math.abs(by)===1?' point':' points'):'')+since}
// one row to press: the words, and the day or state at the side; what can be done with it opens under that row only
function line(p,e,big){
  var key=p.id+'/'+e.id,late=p.kind==='dates'&&e.date<iso(),name=whole(p,e),open=opened===key&&!p.from,move=big?moved(p):'';
  var text=el('span',{class:'rec-text'},big?el('span',{class:'rec-big'},[el('span',{class:'rec-fig'},p.figure),e.text?el('span',{class:'rec-of'},e.text):null]):name);
  if(move)text.append(el('small',{class:'rec-move'},move));
  if(e.by==='agent')text.append(el('small',{class:'rec-by'},'Added by your agent'));
  var side=p.kind==='dates'?day(e.date)+(late?', late':''):e.state==='done'?'Done':'';
  var inner=[text,side?el('span',{class:'rec-side'},side):null];
  var li=el('li',{'data-entry':e.id,class:((e.state==='done'?'rec-done ':'')+(late?'rec-late ':'')+(open?'rec-on':'')).trim()||undefined});
  if(p.kind==='states'){
    var tick=el(p.from?'span':'button',p.from?{class:'rec-box','aria-hidden':'true'}:{type:'button',class:'rec-box','data-state':e.state==='done'?'open':'done','data-part-id':p.id,'data-entry-id':e.id,'data-k':'tick-'+key,'aria-pressed':String(e.state==='done'),'aria-label':(e.state==='done'?'Open again: ':'Done: ')+name});
    tick.append(el('i',{},e.state==='done'?'\u2713':''));li.append(tick)}
  if(p.from){li.append(el('div',{class:'rec-row'},inner));return li}
  li.append(el('button',{type:'button',class:'rec-row','aria-label':big?name+(move?', '+move:'')+(e.by==='agent'?', added by your agent':''):undefined,'data-row':key,'data-k':'row-'+key,'aria-expanded':String(open)},inner));
  if(open){var at=function(what){return {class:'rec-quiet','data-part-id':p.id,'data-entry-id':e.id,'data-k':what+key}},does=el('div',{class:'rec-do',role:'group','aria-label':'For '+name});
    does.append(button('Change',Object.assign({'data-change':true},at('ch-'))));
    if(p.kind==='states')does.append(button(e.state==='done'?'Open again':'Done',Object.assign({'data-state':e.state==='done'?'open':'done'},at('do-'))));
    does.append(button('Take out',Object.assign({'data-out':true},at('out-'))));li.append(does)}
  return li}
function input(at){return el('input',Object.assign({autocomplete:'off',maxlength:'200'},at))}
// a line being changed stands where it stood
function change(p,e){
  var f=el('form',{class:'rec-edit',novalidate:true},[input({name:'text','data-k':'edit','aria-label':p.kind==='figure'?'The number':'What',value:whole(p,e)}),p.kind==='dates'?input({name:'date',type:'date','aria-label':'Day',value:e.date}):null,
    el('div',{class:'rec-do'},[el('button',{type:'submit',class:'rec-go'},'Keep'),button('Cancel',{class:'rec-quiet','data-cancel':true})])]);
  f.addEventListener('submit',function(ev){ev.preventDefault();var b={a:'change',part:p.id,entry:e.id,text:f.elements.text.value};if(f.elements.date)b.date=f.elements.date.value;act(b,'Changed.','row-'+p.id+'/'+e.id,function(){editing=null;opened=null})});
  return el('li',{'data-entry':e.id},f)}
// the one quiet row at the foot of a card: always there, Enter adds and it stays for the next one
function adder(p){
  var d=drafts[p.id]||{};
  var f=el('form',{class:'rec-add'+(d.text?' has':''),novalidate:true,'data-add':p.id},[
    input({name:'text','data-k':'add-'+p.id,'aria-label':'Add to '+p.name,placeholder:p.kind==='figure'?'New number, such as 1250':'Add a line',enterkeyhint:'done',value:d.text}),
    p.kind==='dates'?input({name:'date',type:'date','data-k':'day-'+p.id,'aria-label':'Day for '+p.name,value:d.date||iso()}):null,
    el('button',{type:'submit',class:'rec-go'},'Add')]);
  f.addEventListener('input',function(){drafts[p.id]={text:f.elements.text.value,date:f.elements.date&&f.elements.date.value};f.classList.toggle('has',!!f.elements.text.value)});
  var busy=false;
  f.addEventListener('submit',function(ev){ev.preventDefault();if(busy)return;busy=true;var b={a:'add',part:p.id,text:f.elements.text.value};if(f.elements.date)b.date=f.elements.date.value;
    var day_=b.date;act(b,'Added.','add-'+p.id,function(){drafts[p.id]={text:'',date:day_}}).then(function(){busy=false})});
  return f}
function field(label,at){var id='rec-f'+(field.n=(field.n||0)+1);var i=el(at.options?'select':'input',Object.assign({id:id,autocomplete:'off'},at,{options:undefined}),(at.options||[]).map(function(o){return el('option',{value:o[0],selected:o[0]===at.value},o[1])}));return [el('label',{for:id},label),i]}
// every change is one post; the answer is the cards as they are now
function act(b,words,focus,then){
  return call(b).then(function(r){
    if(!r.ok){say(r.why);return false}
    if(then)then();D=r.data;drawn='';draw(true);
    say(words,D.canUndo&&b.a!=='undo'&&b.a!=='cards');
    var n=find(focus)||root.querySelector('#rec-h');n.focus({preventScroll:true});if(n.scrollIntoView&&body.contains(n))n.scrollIntoView({block:'nearest'});
    return true})}
function find(k){return k&&[].filter.call(root.querySelectorAll('[data-k]'),function(x){return x.getAttribute('data-k')===k})[0]}
// the two questions again, for somebody already set up
function setup(){
  var found=[],work=field('What are you working on?',{name:'work',maxlength:'200'}),kind=field('Or the closest kind',{name:'kind',options:[['','From my words']].concat(D.trades)});
  var own=field('A card of your own',{name:'own',maxlength:'40'}),holds=field('What it holds',{name:'ownkind',options:Object.keys(D.kinds).map(function(k){return [k,D.kinds[k]]}),value:'list'});
  var file=field('Or show a list you have: a .csv or .md file in this folder',{name:'from',maxlength:'200',placeholder:'stock.csv'});
  var list=el('div',{class:'rec-ticks',role:'group','aria-label':'Suggested cards'});
  var f=el('form',{class:'rec-card rec-setup','aria-label':'Choose cards'},[].concat(work,kind,el('div',{class:'rec-do'},button('Suggest cards',{'data-suggest':true})),list,own,holds,file,
    el('div',{class:'rec-do'},[el('button',{type:'submit',class:'rec-go'},'Put these on my dashboard'),button('Cancel',{'data-cancel':true})])));
  function ask(){call({a:'suggest',work:f.elements.work.value,kind:f.elements.kind.value}).then(function(r){
    if(!r.ok)return say(r.why);
    found=r.data.cards.filter(function(c){return !D.parts.some(function(p){return p.name.toLowerCase()===c.name.toLowerCase()})});
    list.replaceChildren.apply(list,found.length?found.map(function(c,i){var id='rec-s'+i;return el('label',{class:'rec-tick',for:id},[el('input',{type:'checkbox',id:id,name:'s'+i,checked:c.on}),c.name])}):[el('p',{class:'rec-of'},'You already have every card I would suggest.')])})}
  f.querySelector('[data-suggest]').addEventListener('click',ask);
  f.elements.work.addEventListener('keydown',function(e){if(e.key==='Enter'){e.preventDefault();ask()}});
  f.addEventListener('submit',function(e){e.preventDefault();var cards=found.filter(function(c,i){var x=f.elements['s'+i];return x&&x.checked});var mine=f.elements.own.value.trim(),from=f.elements.from.value.trim();if(from)cards.push({name:mine||from.split('/').pop().replace(/\.\w+$/,''),kind:'list',from:from});else if(mine)cards.push({name:mine,kind:f.elements.ownkind.value});
    act({a:'cards',cards:cards},'Cards added.','setup',shutSetup)});
  yours=el('div',{class:'rec-yours'});
  panel=el('div',{class:'rec-setup'},[yours,f]);asking=null;draw(true);f.elements.work.focus()}
function shutSetup(){panel=yours=asking=null}
function manage(){
  function item(words,buttons){return el('li',{},[el('span',{class:'rec-text'},words),el('div',{class:'rec-do'},buttons)])}
  function group(name,items){return items.length?el('section',{class:'rec-card','aria-label':name},[el('h3',{},name),el('ul',{},items)]):null}
  function n(c){return c===1?'1 line':c+' lines'}
  var a=document.activeElement,k=a&&yours.contains(a)?a.getAttribute('data-k'):null;
  yours.replaceChildren.apply(yours,[
    group('On your dashboard',D.parts.map(function(p){
      if(asking!==p.id)return item(p.name,[button('Remove',{class:'rec-quiet','data-ask':p.id,'data-k':'drop-'+p.id,'aria-label':'Remove the card '+p.name})]);
      return item('Remove the card '+p.name+(p.from?', which shows your file '+p.from+'? Your file stays as it is.':' with its '+n(p.entries.length)+'? It can be put back here.'),
        [button('Remove '+p.name,{'data-drop':p.id,'data-k':'yes-'+p.id}),button('Keep it',{class:'rec-quiet','data-keep':p.id,'data-k':'keep-'+p.id})])})),
    group('Removed cards',D.removed.cards.map(function(c){return item(c.name+', '+n(c.lines),[button('Put back',{'data-restore':c.id,'data-k':'res-'+c.id,'aria-label':'Put back the card '+c.name})])})),
    group('Lines taken out',D.removed.lines.map(function(l){return item(l.text+', from '+l.card,[button('Put back',{'data-back':l.part,'data-entry-id':l.id,'data-k':'back-'+l.id,'aria-label':'Put back '+l.text})])}))
  ].filter(Boolean));
  var x=find(k);if(x)x.focus({preventScroll:true})}
function shutFull(){var was=full;full=null;draw(true);var b=find('full-'+was)||find('add-'+was);if(b)b.focus()}
function pressed(e){
  var b=e.target.closest('button');if(!b)return;var d=b.dataset;
  if(d.view)return void go(d.view);
  if(d.music!==undefined){var mb=musicButton();if(mb)mb.click();draw(true);return}
  if(d.range){range[part]=d.range;draw(true);return}
  if(d.own){var to=d.own;go('overview');full=to;draw(true);var back=find('all');if(back)back.focus();return}
  if(d.undo!==undefined)return void act({a:'undo'},'Taken back.','x');
  if(d.cancel!==undefined&&panel){shutSetup();draw(true);var sb=find('setup');if(sb)sb.focus();return}
  if(d.cancel!==undefined){var was=editing;editing=null;draw(true);var n=find('row-'+was);if(n)n.focus();return}
  if(d.setup!==undefined){if(panel){shutSetup();draw(true);return}return setup()}
  if(d.ask){asking=d.ask;manage();var q=find('keep-'+d.ask);if(q)q.focus();return}
  if(d.keep){asking=null;manage();var q2=find('drop-'+d.keep);if(q2)q2.focus();return}
  if(d.drop)return void act({a:'drop',part:d.drop},'Card removed. It can be put back under Choose cards.','x',function(){asking=null});
  if(d.restore)return void act({a:'restore',part:d.restore},'Card put back.','x');
  if(d.back)return void act({a:'back',part:d.back,entry:d.entryId},'Line put back.','x');
  if(d.full){full=d.full;draw(true);body.scrollTop=0;var al=find('all');if(al)al.focus();return}
  if(d.all!==undefined)return void shutFull();
  if(d.row){opened=opened===d.row?null:d.row;editing=null;draw(true);var r=find('row-'+d.row);if(r)r.focus();return}
  var id=d.partId,key=id+'/'+d.entryId;if(!id)return;
  if(d.state)return void act({a:'change',part:id,entry:d.entryId,state:d.state},d.state==='done'?'Done.':'Open again.',(d.k||'').indexOf('tick-')===0?'tick-'+key:'row-'+key);
  if(d.out!==undefined)return void act({a:'out',part:id,entry:d.entryId},'Taken out.','box-'+id,function(){opened=null});
  if(d.change!==undefined){editing=key;draw(true);var f=find('edit');if(f)f.focus()}}
// days coming up stand under late, today, this week and later; what is ticked off goes to the foot
function when(d){return d<iso()?'Late':d===iso()?'Today':d<=iso(6)?'This week':'Later'}
function words(p){
  if(p.kind==='states')return 'still open';
  if(p.kind==='list')return 'on the list';
  var late=p.entries.filter(function(e){return e.date<iso()}).length;return (p.figure==='1'?'day':'days')+(late?', '+late+' late':'')}
function card(p){
  var all=full===p.id,c=el('section',{class:'rec-card'+(all?' rec-full':''),'data-part':p.id,'data-k':'box-'+p.id,tabindex:'-1','aria-labelledby':'rec-n-'+p.id},[el('div',{class:'rec-title'},[el('h3',{id:'rec-n-'+p.id},p.name),all?button('All cards',{class:'rec-quiet','data-all':true,'data-k':'all'}):null])]);
  if(p.wrong)c.append(el('p',{class:'rec-wrong'},p.wrong));
  if(p.from)c.append(el('p',{class:'rec-of'},'From your file '+p.from+', read only'+(p.columns?'. Columns: '+p.columns:'')));
  var top=p.kind==='figure'&&p.entries.length?p.entries[p.entries.length-1]:null;
  if(top)c.append(el('ul',{class:'rec-now','aria-label':p.name+', now'},editing===p.id+'/'+top.id?change(p,top):line(p,top,true)));
  else if(p.figure!==null){var w=words(p);c.append(el('div',{class:'rec-big'},[el('p',{class:'rec-fig'},p.figure),w?el('p',{class:'rec-of'},w):null]))}
  else if(!p.wrong)c.append(el('p',{class:'rec-empty'},EMPTY[p.kind]));
  var lines=p.kind==='figure'?p.entries.slice(0,-1).reverse():p.kind==='states'?p.entries.filter(function(e){return e.state!=='done'}).concat(p.entries.filter(function(e){return e.state==='done'})):p.entries;
  var long=lines.length>FIRST+1,shown=all||!long?lines:lines.slice(0,FIRST),group=null,ul=null;
  shown.forEach(function(e){
    var g=p.kind==='dates'?when(e.date):'';
    if(!ul||g!==group){group=g;if(g)c.append(el('h4',{class:g==='Late'?'rec-h-late':undefined},g));ul=el('ul',{'aria-label':(g?g+', ':'')+p.name});c.append(ul)}
    ul.append(editing===p.id+'/'+e.id?change(p,e):line(p,e))});
  var foot=el('div',{class:'rec-end'});
  if(!all&&long)foot.append(button('Show all '+lines.length,{class:'rec-quiet','data-full':p.id,'data-k':'full-'+p.id,'aria-label':'Show all '+lines.length+' lines of '+p.name}));
  if(!p.from&&(!p.wrong||p.entries.length))foot.append(adder(p));
  c.append(foot);
  return c}
// What the project's notes and the tools' records say of the work (/work.json): cards nobody types into. Each line names
// its place; a card with nothing on it says what would fill it.
var WORK=[['needs','Needs you','waiting for you'],['doing','Running','pieces of work in progress'],['planned','Planned','planned'],['stuck','Stuck','stuck'],['finished','Finished','tickets in the last 7 days'],['spend','Used and limits',''],
  ['unsure',"Can't tell",'not clear'],['next','Next step',''],['handovers','Left half done','to go on with'],['budget','Spending limits','written down'],['decisions','Decided','written down'],['rules','Rules','written down'],['progress','Done, as noted','noted'],['helpers','Agent jobs','in the last 7 days'],['verdicts','Verdicts','written down'],['clients','Clients','on your lists']];
var ALWAYS=6;
// the cards of a part the project may not have: such a project shows nothing of it, not even what would fill it
var PART={budget:'money',decisions:'decisions',rules:'rules',verdicts:'auditor',clients:'clients'};
function workLine(k,x){
  var small=[k==='finished'&&!x.ticket?'Agent job':'',x.who,x.kind].filter(Boolean).join(', '),why=(x.why||[]).slice();if(x.told)why.push(x.told);
  if(k==='spend'){why=x.says?['Used: '+x.used]:[];why.push(x.says||x.limit!==x.used?'Limit: '+x.limit:x.used)}
  if(k==='budget')why.unshift('Limit '+x.limit);
  var end={working:'At work',silent:'Silent',finished:'Finished',failed:'Stopped by an error',stopped:'Stopped by you',unknown:"Can't tell"}[x.end];
  var side=k==='helpers'?end+(x.end==='working'?'':', '+day(x.day)):k==='finished'&&x.day===W.today?'Today':x.day?day(x.day):'';
  return el('li',{class:x.late?'rec-late':undefined},el('div',{class:'rec-row'},[el('span',{class:'rec-text'},[x.text,small?el('small',{},small):null,why.length?el('small',{},why.join('. ')):null,el('small',{class:'rec-src','data-src':x.source},(/^[^ ,]+\.(jsonl|json|md)\b/.test(x.source)?'From the file ':'From ')+x.source)]),side?el('span',{class:'rec-side'},side):null]))}
// Today in a few lines: what finished, what failed or stands, how many are at work. Nothing to say, no card.
var TODAY_LINES=3;
function todayCard(){
  var f=W.finished,done=(f.lines||[]).filter(function(x){return x.day===W.today}),bad=W.stuck.total,on=W.doing.total;
  if(!done.length&&!bad&&!on)return null;
  // tickets and agents' jobs are counted apart, as everywhere else
  var tk=done.filter(function(x){return x.ticket}).length,jb=done.length-tk,fin=[tk?tk+(tk===1?' ticket':' tickets'):'',jb?jb+(jb===1?' agent job':' agent jobs'):''].filter(Boolean).join(' and ');
  var said=[fin?fin+' finished':W.unread?'Can\u2019t tell what finished':'Nothing finished yet',on?on+(on===1?' piece':' pieces')+' of work in progress':'',bad?bad+' stuck or failed':''].filter(Boolean).join(', ')+'.';
  var c=el('section',{class:'work-card rec-today','aria-labelledby':'rec-today-h'},[el('h3',{id:'rec-today-h'},'What your agents did today'),el('p',{class:'rec-of'},said)]);
  if(done.length)c.append(el('ul',{'aria-label':'Finished today'},done.slice(0,TODAY_LINES).map(function(x){return el('li',{},el('span',{class:'rec-text'},(x.who?x.who+': ':'')+x.text))})));
  if(done.length>TODAY_LINES)c.append(el('div',{class:'rec-do'},button('See all that finished today',{'data-view':'finished','data-k':'today-all',class:'rec-quiet'})));
  return c}
function workCard(w){
  var k=w[0],p=W[k],id='work:'+k,all=full===id,long=p.lines.length>FIRST+1,c=el('section',{class:'work-card'+(all?' rec-full':''),'data-work':k,'aria-labelledby':'rec-w-'+k},[el('div',{class:'rec-title'},[el('h3',{id:'rec-w-'+k},w[1]),all?button('All cards',{class:'rec-quiet','data-all':true,'data-k':'all'}):null])]);
  if(p.total&&w[2])c.append(el('div',{class:'rec-big'},[el('p',{class:'rec-fig'},String(p.total)),el('p',{class:'rec-of'},w[2]+(k==='finished'?', '+p.today+' today':k==='helpers'?', '+p.today+' today':''))]));
  // how many agents are at work is the page's own count, never the number of lines on this card
  if(k==='doing'&&W.atWork!==undefined)c.append(el('p',{class:'rec-of'},W.atWork===1?'1 agent working':(W.atWork||'No')+' agents working'));
  if(!p.total&&!(k==='finished'&&p.lines.length))c.append(el('p',{class:'rec-empty'},p.empty));
  if(k==='finished'&&p.helperJobs.week)c.append(el('p',{class:'rec-of'},'Agent jobs finished: '+p.helperJobs.week+' in the last 7 days, '+p.helperJobs.today+' today'));
  if(p.reading||(W.reading&&(k==='finished'||k==='helpers')))c.append(el('p',{class:'rec-of'},'Still reading the older records.'));
  if(k==='finished'&&p.total&&p.undated)c.append(el('p',{class:'rec-of'},p.undated+' more without a day.'));
  if(p.lines.length)c.append(el('ul',{'aria-label':w[1]},(all||!long?p.lines:p.lines.slice(0,FIRST)).map(function(x){return workLine(k,x)})));
  if(p.total>p.lines.length&&(all||!long))c.append(el('p',{class:'rec-of'},'The first '+p.lines.length+' of '+p.total+' are shown.'));
  if(!all&&long)c.append(el('div',{class:'rec-end'},button('Show all '+p.lines.length,{class:'rec-quiet','data-full':id,'data-k':'full-'+id,'aria-label':'Show all '+p.lines.length+' lines of '+w[1]})));
  return c}
function workCards(){
  if(!W||!W.any)return [];
  var one=WORK.filter(function(w){return full==='work:'+w[0]&&W[w[0]].total});if(one.length)return one.map(workCard);
  if(full)return [];
  // the first cards always stand there; of the others, those with something on them, and one card for what would fill the rest
  var out=WORK.filter(function(w,i){return i<ALWAYS||W[w[0]].total}).map(workCard),rest=WORK.filter(function(w,i){return i>=ALWAYS&&!W[w[0]].total&&W[w[0]].empty&&(!PART[w[0]]||W.have[PART[w[0]]])});
  if(rest.length)out.push(el('section',{class:'work-card','data-work':'rest','aria-labelledby':'rec-w-rest'},[el('div',{class:'rec-title'},el('h3',{id:'rec-w-rest'},'Not here yet')),el('ul',{'aria-label':'Not here yet'},rest.map(function(w){return el('li',{},el('div',{class:'rec-row'},el('span',{class:'rec-text'},[w[1],el('small',{},W[w[0]].empty)])))}))]));
  return out}
// an empty dashboard has one next thing
function start(filled){
  return el('div',{class:'rec-start'},[el('p',{},filled?'These cards fill themselves. A card of your own holds a figure, a list, things to tick off or days coming up.':'No cards yet. A card holds a figure, a list, things to tick off or days coming up.'),button('Choose your cards',{class:'rec-go','data-setup':true,'data-k':'start'})])}
// The parts of the page: the list at the side. Overview has the person's own cards and the cards that fill themselves.
var PARTS=[['overview','Overview'],['needs','Needs you','needs'],['running','Running','doing'],['planned','Planned','planned'],['finished','Finished','finished'],['stuck','Stuck','stuck'],['verdicts','Verdicts','verdicts'],['clients','Clients','clients'],['alerts','Alerts'],['music','Music'],['helpers','Agent jobs','helpers'],['search','Search']];
// parts a project may not have: no name in the list until its files hold the thing
function there(k){return k!=='verdicts'&&k!=='clients'||!!(W&&W[k]&&(W[k].total||W.have[PART[k]]))}
var part='overview',only=false,range={finished:'today',helpers:'today'},query='',box=null,nav=null,items={},heard=null,MOST=50;
var TODAY_EMPTY={finished:'Nothing finished today. A ticket shows here once its status is resolved, and an agent\u2019s job once it ends. Last 7 days has the earlier ones.',helpers:'No agent job ran today. One shows here once your main assistant hands work to an agent. Last 7 days has the earlier ones.'};
var NO_ALERTS='Nothing has rung yet. A question for you or a stuck job shows here.';
function alerts(){try{var a=window.officeAlerts;return a&&a.list?a.list()||[]:[]}catch(e){return []}}
function listen(){var a=window.officeAlerts;if(!a||a===heard||!a.onChange)return;heard=a;a.onChange(function(){if(root&&!root.hidden)draw()})}
function counts(){var n={};PARTS.forEach(function(p){var w=p[2]&&W&&W[p[2]];if(!w)return;
    // a part that opens on today counts today, and says so
    n[p[0]]=p[0]==='finished'||p[0]==='helpers'?(w.today?w.today+' today':0):w.total});var unheard=alerts().filter(function(a){return !a.seen}).length;n.alerts=unheard?unheard+' new':0;return n}
function side(){
  var n=counts();
  var at=0,ul=nav.firstChild;
  PARTS.forEach(function(p){var li=items[p[0]];if(there(p[0])){if(ul.children[at]!==li)ul.insertBefore(li,ul.children[at]||null);at++}else if(li.parentNode){var had=li.contains(document.activeElement);li.remove();if(had)nav.querySelector('button').focus()}})
  PARTS.forEach(function(p){var b=items[p[0]].firstChild,c=b.querySelector('.rec-n'),v=n[p[0]]?String(n[p[0]]):'';
    if(c.textContent!==v)c.textContent=v;c.hidden=!v;
    if(p[0]===part)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')})}
function go(to){
  part=to;only=false;opened=editing=full=null;shutSetup();say('');draw(true);body.scrollTop=0;
  // what was read here is seen at the bell too; after the draw, so that what was new still says so
  if(to==='alerts'&&window.officeAlerts&&window.officeAlerts.markSeen)setTimeout(window.officeAlerts.markSeen,1500);
  var b=nav.querySelector('[data-view="'+to+'"]');b.focus({preventScroll:true});b.scrollIntoView({block:'nearest',inline:'nearest'})}
function when_(ms){var d=new Date(ms),t=d.toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit'}),on=new Date(d-d.getTimezoneOffset()*60000).toISOString().slice(0,10);return on===iso()?'Today '+t:day(on)+', '+t}
function shell(id,title,kids){return el('section',{class:'work-card rec-part','data-show':id,'aria-labelledby':'rec-p-h'},[el('h3',{id:'rec-p-h'},title)].concat(kids))}
function listPart(id,title,key){
  var p=W&&W[key];if(!p)return shell(id,title,el('p',{class:'rec-empty'},'Reading your project\u2019s records.'));
  var ranged=id==='finished'||id==='helpers',today=ranged&&range[id]==='today',all=only?p.lines.filter(function(x){return x.ticket}):p.lines,lines=today?all.filter(function(x){return x.day===W.today}):all,total=only?lines.length:today?p.today:p.total,kids=[];
  if(only){title='Tickets '+title.toLowerCase();kids.push(el('div',{class:'rec-do'},button('Show everything, not only tickets',{'data-view':id,'data-k':'every'})))}
  if(ranged)kids.push(el('div',{class:'rec-do rec-range',role:'group','aria-label':'Which days'},[['today','Today'],['week','Last 7 days']].map(function(r){return button(r[1],{'data-range':r[0],'data-k':'range-'+r[0],'aria-pressed':String(range[id]===r[0])})})));
  if(total)kids.push(el('div',{class:'rec-big'},[el('p',{class:'rec-fig'},String(total)),el('p',{class:'rec-of'},{needs:'waiting for you',running:'in progress',planned:'planned',stuck:'pieces of work stuck or failed',verdicts:'written down',clients:'on your lists'}[id]||(id==='finished'?'tickets ':'')+(today?'today':'in the last 7 days'))]));
  if(id==='finished'&&!only&&p.helperJobs.week)kids.push(el('p',{class:'rec-of'},'Agent jobs finished: '+(today?p.helperJobs.today+' today':p.helperJobs.week+' in the last 7 days')));
  if(!total&&!(id==='finished'&&lines.length))kids.push(el('p',{class:'rec-empty'},only?'No ticket here now.':today&&(p.total||p.lines.length)?TODAY_EMPTY[id]:p.empty));
  if(p.reading||(W.reading&&ranged))kids.push(el('p',{class:'rec-of'},'Still reading the older records.'));
  if(lines.length)kids.push(el('ul',{'aria-label':title},lines.map(function(x){return workLine(key,x)})));
  if(total>lines.length)kids.push(el('p',{class:'rec-of'},'The first '+lines.length+' of '+total+' are shown.'));
  // finished tickets that do not say on which day are named, whichever days are asked for
  if(id==='finished'&&p.undatedLines&&p.undatedLines.length)kids.push(el('h4',{},'The day is not written'),el('ul',{'aria-label':'Finished, the day not written'},p.undatedLines.map(function(x){return workLine(key,x)})));
  return shell(id,title,kids)}
function alertsPart(){
  var list=alerts();
  return shell('alerts','Alerts',list.length?el('ul',{'aria-label':'Alerts'},list.map(function(a){
    var about=[a.type==='stuck'?'Stuck':a.type==='hello'?'Hello':'Needs you',a.who,a.seen?'':'New'].filter(Boolean).join(', ');
    return el('li',{},el('div',{class:'rec-row'},[el('span',{class:'rec-text'},[a.text,el('small',{},about)]),el('time',{class:'rec-side',datetime:new Date(a.at).toISOString()},when_(a.at))]))})):el('p',{class:'rec-empty'},NO_ALERTS))}
// the person's own music: the office brings none. The page's sound button plays it, and this press is that press.
function musicButton(){return [].filter.call(document.querySelectorAll('.soundbtn'),function(b){return b.textContent.indexOf('Music')===0})[0]}
var tune=null;
function musicPart(){
  if(tune===null)officeFetch('/sound.json',{cache:'no-store',headers:{'x-office-key':KEY}}).then(function(r){return r.ok?r.json():{}}).then(function(j){tune=j.music||'';draw()}).catch(function(){});
  var b=musicButton(),on=!!b&&b.getAttribute('aria-pressed')==='true';
  if(tune===null||tune&&!b)return shell('music','Music',el('p',{class:'rec-empty'},'Looking for your music.'));
  if(!tune)return shell('music','Music',el('p',{class:'rec-empty'},'No music yet. Put one mp3, wav or ogg file in the folder .office/music of your project, then reload the page. The office comes with none.'));
  return shell('music','Music',[el('p',{class:'rec-of'},tune+(on?' is playing.':' is not playing.')),button(on?'Stop':'Play',{'data-music':true,'data-k':'music'})])}
// every list of the work and every line of the person's own cards, each word of the query somewhere in it
var LOOK=[['needs','Needs you'],['doing','Running'],['planned','Planned'],['stuck','Stuck'],['finished','Finished'],['unsure',"Can't tell"],['next','Next step'],['handovers','Left half done'],['budget','Spending limits'],['decisions','Decided'],['rules','Rules'],['progress','Done, as noted'],['helpers','Agent jobs'],['verdicts','Verdicts'],['clients','Clients']];
function found(){
  var words_=query.toLowerCase().split(/\s+/).filter(Boolean);if(!words_.length)return null;
  function has(list){var t=list.filter(Boolean).join(' ').toLowerCase();return words_.every(function(w){return t.indexOf(w)>=0})}
  var groups=[],total=0;
  function add(name,rows){if(!rows.length)return;total+=rows.length;
    groups.push(el('h4',{},name+', '+rows.length));groups.push(el('ul',{'aria-label':name},rows.slice(0,MOST).map(function(r){return r()})));
    if(rows.length>MOST)groups.push(el('p',{class:'rec-of'},'The first '+MOST+' are shown. Type more to narrow them.'))}
  var mine=[];D.parts.forEach(function(p){p.entries.forEach(function(e){var name=whole(p,e),on=p.kind==='dates'&&e.date?day(e.date):'';
    if(has([name,p.name,on,e.date]))mine.push(function(){return hit(p,e,name,on)})})});
  add('Your work',mine);
  if(W)LOOK.forEach(function(g){var p=W[g[0]];if(p)add(g[1],p.lines.filter(function(x){return has([x.text,x.who,x.kind,(x.why||[]).join(' '),x.source,x.mends])}).map(function(x){return function(){return workLine(g[0],x)}}))});
  return {total:total,groups:groups}}
// a line of the person's own card: pressing it opens that card in Overview, where it can be worked on
function hit(p,e,name,on){
  var b=button('',{class:'rec-row','data-own':p.id,'data-k':'hit-'+p.id+'/'+e.id});
  b.append(el('span',{class:'rec-text'},[name,el('small',{},'On your card '+p.name+(e.state==='done'?', done':''))]));if(on)b.append(el('span',{class:'rec-side'},on));
  return el('li',{},b)}
function searchPart(){
  if(!box){
    var i=el('input',{type:'search',id:'rec-q',name:'q',autocomplete:'off',maxlength:'200','data-k':'q',placeholder:'A word, a name, a card'});
    box=shell('search','Search',[el('label',{for:'rec-q'},'Search your work and your cards'),i,el('p',{class:'rec-of rec-count','aria-live':'polite'}),el('div',{class:'rec-found'})]);
    i.addEventListener('input',function(){query=i.value;draw(true)})}
  var i2=box.querySelector('input');if(i2.value!==query)i2.value=query;
  var r=found(),c=box.querySelector('.rec-count'),text=!r?'':r.total===1?'1 line found':r.total+' lines found';
  if(c.textContent!==text)c.textContent=text;
  var out=box.querySelector('.rec-found');
  if(!r)out.replaceChildren(el('p',{class:'rec-empty'},'Type a word to look through your cards, what waits for you, what is planned, running, stuck and finished, and the notes.'));
  else if(!r.total)out.replaceChildren(el('p',{class:'rec-empty'},'Nothing has those words. A line shows here once a card or a record holds them.'));
  else out.replaceChildren.apply(out,r.groups);
  return box}
function drawPart(){
  var a=document.activeElement,k=a&&body.contains(a)?a.getAttribute('data-k'):null,top=body.scrollTop,p=PARTS.filter(function(x){return x[0]===part})[0];
  var n=part==='search'?searchPart():part==='alerts'?alertsPart():part==='music'?musicPart():listPart(part,p[1],p[2]);
  if(n.parentNode!==body){body.replaceChildren();if(D)D.wrong.forEach(function(w){body.append(el('p',{class:'rec-wrong'},w))});body.append(n)}
  body.scrollTop=top;
  var f=find(k);if(f&&f!==document.activeElement)f.focus({preventScroll:true})}
function draw(force){
  if(!D)return;listen();if(!there(part))part='overview';side();var filled=!!(W&&W.any),m=musicButton(),now=JSON.stringify([D,W&&Object.assign({},W,{built:0}),part,range,query,alerts(),tune,m&&m.getAttribute('aria-pressed')])+iso();
  if(!force&&(now===drawn||editing))return;drawn=now;
  var sb0=root.querySelector('[data-k=setup]');sb0.hidden=part!=='overview'||(!D.parts.length&&!panel);sb0.textContent=panel?'Done choosing':'Choose cards';
  if(part==='overview')body.removeAttribute('tabindex');else{body.setAttribute('tabindex','0');return drawPart()}
  if(panel){if(panel.parentNode!==body)body.replaceChildren(panel);manage();return}
  var a=document.activeElement,k=a&&body.contains(a)?a.getAttribute('data-k'):null,sel=k&&a.tagName==='INPUT'&&a.type==='text'?[a.selectionStart,a.selectionEnd]:null,top=body.scrollTop;
  body.replaceChildren();
  D.wrong.forEach(function(w){body.append(el('p',{class:'rec-wrong'},w))});
  if(filled)W.wrong.forEach(function(w){body.append(el('p',{class:'rec-wrong'},w))});
  var one=D.parts.filter(function(p){return p.id===full}),work=workCards();if(!one.length&&!(work.length===1&&full==='work:'+work[0].getAttribute('data-work'))){full=null;work=workCards()}
  if(!D.parts.length&&!full&&!filled)body.append(start(filled));
  // what waits for the person stands first; their own cards follow and keep their place; the other cards that fill themselves have a grid below
  if(!full&&work.length)body.append(el('div',{class:'work-grid'},[work.shift()]));
  // right under it, what the agents did today in a few lines, so that it is seen without scrolling
  if(!full&&filled){var did=todayCard();if(did)body.append(did)}
  if(D.parts.length&&(!full||one.length)||!filled&&!full)body.insertBefore(el('h3',{class:'rec-sub'},'Your work'),body.querySelector('.rec-start'));
  body.append(el('div',{class:'rec-grid'},(full?one:D.parts).map(card)));
  if(work.length&&!one.length){if(!full)body.append(el('h3',{class:'rec-sub'},'From your records'));if(!full&&!D.parts.length)body.append(start(filled));body.append(el('div',{class:'work-grid'},work))}
  // cards with nothing on them: the first one says where to begin, in the place of its own empty words, so nothing moves later
  if(D.parts.length&&!full&&!D.parts.some(function(p){return p.entries.length||p.from||p.wrong})){var c0=body.querySelector('.rec-card'),e0=c0.querySelector('.rec-empty');c0.classList.add('rec-next');e0.textContent='Start here: type the first line below and press Enter.'}
  body.scrollTop=top;
  var n=find(k);if(n){n.focus({preventScroll:true});if(sel)n.setSelectionRange(sel[0],sel[1])}}
// the work is asked for beside the cards; without an answer the cards are as they were
function work(){return officeFetch('/work.json',{cache:'no-store',headers:{'x-office-key':KEY}}).then(function(r){return r.ok?r.json():null}).catch(function(){return null})}
var turn=0;
function load(){var mine=++turn;return Promise.all([call(),work()]).then(function(a){var r=a[0];if(mine!==turn)return;if(a[1])W=a[1];if(r.ok&&r.data){D=r.data;draw()}else if(!D)say(r.why)})}
function build(){
  note=el('p',{class:'rec-note',role:'status'});undo=button('Undo',{'data-undo':true,'data-k':'undo',hidden:true});body=el('div',{class:'rec-body'});
  PARTS.forEach(function(p){items[p[0]]=el('li',{},button([p[1],el('span',{class:'rec-n',hidden:true})],{'data-view':p[0]}))});
  nav=el('nav',{class:'rec-nav glass','aria-label':'Parts of your records'},el('ul',{},PARTS.filter(function(p){return there(p[0])}).map(function(p){return items[p[0]]})));
  root=el('div',{id:'rec',role:'dialog','aria-modal':'true','aria-labelledby':'rec-h'},[
    el('header',{class:'rec-head'},[el('h2',{id:'rec-h',tabindex:'-1'},'Dashboard'),el('div',{class:'rec-top'},[button('Choose cards',{'data-setup':true,'data-k':'setup',hidden:true}),button('Back to the office',{id:'rec-x','data-k':'x'})])]),el('div',{class:'rec-main'},[nav,body]),
      el('footer',{class:'rec-foot'},[note,undo])]);
  root.hidden=true;document.body.append(root);
  root.querySelector('#rec-x').addEventListener('click',shut);
  root.addEventListener('click',pressed);
  root.addEventListener('keydown',function(e){
    var at=e.target.closest('.rec-nav button'),step={ArrowDown:1,ArrowRight:1,ArrowUp:-1,ArrowLeft:-1}[e.key];
    if(at&&step){e.preventDefault();var all_=[].slice.call(nav.querySelectorAll('button'));all_[(all_.indexOf(at)+step+all_.length)%all_.length].focus();return}
    if(e.key==='Escape'&&e.target.id==='rec-q'&&query){e.preventDefault();e.stopPropagation();query='';draw(true);return}
    if(e.key==='Escape'){e.stopPropagation();if(panel||e.target.closest('.rec-edit')){shutSetup();editing=null;draw(true);return}if(opened){var w=opened;opened=null;draw(true);var r=find('row-'+w);if(r)r.focus();return}if(full){shutFull();return}shut();return}
    if(e.key!=='Tab')return;
    var f=[].filter.call(root.querySelectorAll('button,input,select,summary,[tabindex="0"]'),function(x){return !x.disabled&&x.offsetParent!==null}),i=f.indexOf(document.activeElement);
    // on a box or a heading, which Tab does not stop at, it goes on from that place
    if(i<0){var from=document.activeElement,after=f.filter(function(x){return from.compareDocumentPosition(x)&4});i=(after.length?f.indexOf(after[0]):f.length)-(e.shiftKey?0:1)}
    e.preventDefault();var n=e.shiftKey?(i<=0?f.length-1:i-1):(i+1)%f.length;if(f[n])f[n].focus()})}
function show(){
  if(!root)build();if(!root.hidden)return;tune=null;from=document.activeElement;say('');opened=editing=full=null;part='overview';query='';range={finished:'today',helpers:'today'};shutSetup();root.hidden=false;
  hidden=[].filter.call(document.body.children,function(x){return x!==root&&!x.inert&&x.tagName!=='SCRIPT'});hidden.forEach(function(x){x.inert=true});
  document.documentElement.classList.add('rec-open');drawn='';side();root.querySelector('#rec-h').focus();load();timer=setInterval(load,2000)}
function shut(){
  root.hidden=true;clearInterval(timer);document.documentElement.classList.remove('rec-open');hidden.forEach(function(x){x.inert=false});hidden=[];
  if(from&&from.isConnected)from.focus()}
document.addEventListener('click',function(e){var b=e.target.closest('[data-records]');if(!b)return;show();var to=b.dataset.part;if(!to)return;go(to);if(b.dataset.tickets!==undefined){only=true;range.finished='week';draw(true)}});
// the office's own Escape is not this view's
})();
