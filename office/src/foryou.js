// "For you": the pages the agents made for the person, newest first. Titles are another's words, so they are set as text.
(function(){
var btn=document.getElementById('foryou'),box=document.getElementById('foryou-box');
if(!btn||!box)return;
var pages=[],open=false,drawn=null;
function el(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e}
function when(ms){var d=new Date(ms),t=d.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'});return d.toDateString()===new Date().toDateString()?'Today, '+t:d.toLocaleDateString([],{month:'short',day:'numeric'})+', '+t}
var head=el('div','fy-head'),shut=el('button','fy-x','Close'),body=el('div','fy-body');
shut.type='button';head.appendChild(el('h2','','For you'));head.appendChild(shut);box.appendChild(head);box.appendChild(body);
box.setAttribute('role','dialog');box.setAttribute('aria-label','For you');btn.setAttribute('aria-expanded','false');
function draw(){var key=JSON.stringify(pages);if(!open||key===drawn)return;drawn=key;body.textContent='';
if(!pages.length){body.appendChild(el('p','fy-none','Pages your agents make for you, such as a report, questions with pictures or a film, will show up here.'));return}
var ul=el('ul');pages.forEach(function(p){var li=el('li'),a=el('a');a.href=p.url;a.appendChild(el('span','fy-title',p.title));var t=el('time','',when(p.at));t.dateTime=new Date(p.at).toISOString();a.appendChild(t);li.appendChild(a);ul.appendChild(li)});
body.appendChild(ul)}
function load(){var key='';try{key=sessionStorage.getItem('office-key')||''}catch(e){}
if(!key)return;
officeFetch('/pages.json',{cache:'no-store',headers:{'x-office-key':key}}).then(function(r){return r.ok?r.json():null}).then(function(j){if(!j||!Array.isArray(j.pages))return;pages=j.pages;draw();dispatchEvent(new Event('officepages'))}).catch(function(){})}
function show(){open=true;drawn=null;box.hidden=false;btn.setAttribute('aria-expanded','true');draw();shut.focus();load()}
function hide(back){if(!open)return;open=false;box.hidden=true;btn.setAttribute('aria-expanded','false');if(back)btn.focus()}
btn.addEventListener('click',function(){if(open)hide(true);else show()});
shut.addEventListener('click',function(){hide(true)});
addEventListener('keydown',function(e){if(e.key==='Escape'&&open){e.stopImmediatePropagation();e.preventDefault();hide(true)}},true);
addEventListener('click',function(e){if(open&&!box.contains(e.target)&&!btn.contains(e.target))hide(false)},true);
// "All pages for you" on a page leads here
function asked(){if(location.hash==='#for-you'){history.replaceState(null,'',location.pathname+location.search);show()}}
addEventListener('hashchange',asked);
// the address of the page a text names by its file, or nothing
window.officeForYou={named:function(text){var s=String(text||'');for(var i=0;i<pages.length;i++){var n=pages[i].name.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');if(new RegExp('(^|[^A-Za-z0-9_.-]|pages/)'+n+'(?![A-Za-z0-9_-])').test(s))return pages[i].url}return ''}};
load();setInterval(function(){if(!document.hidden)load()},15000);
asked();
})();
