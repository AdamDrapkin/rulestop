// The light: the sun's height and direction (NOAA equations) worked out in the page. No outside service.
// With no place given it follows the computer's own clock: the zone's winter hour says how far east or west, and 40 degrees north
// is assumed, or 35 south where the clock has its summer hour in January. Nothing is asked of anyone.
(function(){
function zoneHome(jan,jul){return {lat:jan<jul?-35:40,lon:-Math.max(jan,jul)/4}}
function clockHome(){var y=new Date().getFullYear();return zoneHome(new Date(y,0,1).getTimezoneOffset(),new Date(y,6,1).getTimezoneOffset())}
// the sky from top to bottom, and the glass of the panels, by the sun's height. The glass stays dark enough at every height for
// white words over a white ground (test/sky-hours.test.mjs reads each hour).
var SKY=[[-10,[13,15,45],[39,40,92]],[-2,[50,45,104],[150,86,104]],[6,[63,82,140],[176,112,94]],[20,[50,96,150],[86,112,150]]];
var GLASS=[[-10,[30,33,78]],[-1,[58,30,70]],[4,[58,30,70]],[16,[16,42,88]]];
function step(table,al,k){var i=0;while(i<table.length-2&&al>table[i+1][0])i++;var a=table[i],b=table[i+1];return mixc(a[k],b[k],cl((al-a[0])/(b[0]-a[0]),0,1)).map(Math.round)}
function skyAt(al){return {top:step(SKY,al,1),foot:step(SKY,al,2),glass:step(GLASS,al,1)}}
// The panels are clear glass: the sky behind them stays nearly its own colour, and whatever passes behind is held to where
// the words still read. A dark sky takes white words: every ground, white too, comes out no lighter than W. A light sky
// (fog, and a day of cloud or snow) takes dark words: every ground, black too, comes out no darker than F.
// out = m * behind + k per colour, which is what contrast() and brightness() do, after blur() and saturate().
var VEIL={cloudy:[108,116,146],rain:[96,108,140],heavy:[82,92,124],snow:[120,130,162],storm:[58,54,88],fog:[170,176,194]};
function luma(c){return .2126*c[0]+.7152*c[1]+.0722*c[2]}
function toLuma(c,y){var n=luma(c);return n<=y?c.map(function(v){return Math.round(v*y/Math.max(n,1))}):c.map(function(v){return Math.round(255-(255-v)*(255-y)/Math.max(255-n,1))})}
// Solid: what the clear glass looks like over the middle of this sky, as one full colour, moved away from the words until
// they read 4.8 to 1: darker under white words, paler under dark ones
function rel(c){var v=c.map(function(q){q/=255;return q<=.04045?q/12.92:Math.pow((q+.055)/1.055,2.4)});return .2126*v[0]+.7152*v[1]+.0722*v[2]}
function solidOf(x,sky){var y=.213*sky[0]+.715*sky[1]+.072*sky[2],c=[0,1,2].map(function(i){var q=cl(y+x.s*(sky[i]-y),0,255);return x.g[i]*x.a+cl((x.c*q+127.5*(1-x.c))*x.b,0,255)*(1-x.a)}).map(Math.round);
var ink=rel([21,25,54]);for(var n=0;n<200&&(x.light?(rel(c)+.05)/(ink+.05):1.05/(rel(c)+.05))<4.8;n++)c=c.map(function(v){return x.light?Math.ceil(v+(255-v)*.02):Math.floor(v*.98)});return c}
function glassAt(al,kind){var c=skyAt(al),day=al>-2,mid=mixc(c.top,c.foot,.5),v=VEIL[kind],hue=v?mixc(mid,v,.5):mid;
var light=kind==='fog'||(day&&(kind==='cloudy'||kind==='snow')),m,k,y,g,a=.55,s;
if(!light){var W=112,p=cl(v?({rain:100,heavy:90,storm:60,cloudy:70,snow:70}[kind]||60)*(day?1:.7):luma(mid),15,80);m=Math.max((W-p)/(255-p),.1);k=p*(1-m);y=cl(luma(hue),12,100);s=+cl(.9/m,1,4).toFixed(2)}
else{var q=kind==='fog'?(day?185:140):125,F=kind==='fog'?135:140;m=cl((q-F)/q,.15,.4);k=F;y=kind==='fog'&&day?162:Math.max(luma(hue),170);s=+cl(.7/m,1,3).toFixed(2)}
g=toLuma(hue,y);var B=m+k/127.5;
var x={light:light,g:g,deep:toLuma(hue,Math.min(y,80)),a:a,s:s,c:+(m/B).toFixed(3),b:+B.toFixed(3)};x.solid=solidOf(x,hue);return x}
function glass(al,kind){var doc=document,h=doc.documentElement;if(!h||!h.style)return;
var x=glassAt(al,kind||'plain'),light=x.light&&!!window.CSS&&CSS.supports('(backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))')&&!(window.matchMedia&&matchMedia('(prefers-reduced-transparency:reduce),(prefers-contrast:more)').matches);
if(x.light&&!light)x=glassAt(al,'plain');
h.style.setProperty('--g',x.g.join(' '));h.style.setProperty('--gd',x.deep.join(' '));h.style.setProperty('--gs',x.solid.join(' '));h.style.setProperty('--gf','blur(22px) saturate('+x.s+') contrast('+x.c+') brightness('+x.b+')');
if(light)h.dataset.sky='light';else delete h.dataset.sky}
function sunPos(ms, lat, lon) {
  const R = Math.PI / 180, jd = ms / 86400000 + 2440587.5, T = (jd - 2451545) / 36525;
  const L0 = (280.46646 + T * (36000.76983 + T * 0.0003032)) % 360, M = 357.52911 + T * (35999.05029 - 0.0001537 * T), e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T);
  const C = Math.sin(M * R) * (1.914602 - T * (0.004817 + 0.000014 * T)) + Math.sin(2 * M * R) * (0.019993 - 0.000101 * T) + Math.sin(3 * M * R) * 0.000289;
  const tl = L0 + C, om = 125.04 - 1934.136 * T, lam = tl - 0.00569 - 0.00478 * Math.sin(om * R);
  const eps0 = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60, eps = eps0 + 0.00256 * Math.cos(om * R);
  const dec = Math.asin(Math.sin(eps * R) * Math.sin(lam * R));
  const y = Math.tan(eps * R / 2) ** 2, eqt = 4 / R * (y * Math.sin(2 * L0 * R) - 2 * e * Math.sin(M * R) + 4 * e * y * Math.sin(M * R) * Math.cos(2 * L0 * R) - 0.5 * y * y * Math.sin(4 * L0 * R) - 1.25 * e * e * Math.sin(2 * M * R));
  const utcMin = ((ms / 60000) % 1440 + 1440) % 1440, tst = (utcMin + eqt + 4 * lon + 1440) % 1440, ha = (tst / 4 - 180) * R, la = lat * R;
  const cz = Math.sin(la) * Math.sin(dec) + Math.cos(la) * Math.cos(dec) * Math.cos(ha), z = Math.acos(Math.max(-1, Math.min(1, cz)));
  const az = (Math.atan2(Math.sin(ha), Math.cos(ha) * Math.sin(la) - Math.tan(dec) * Math.cos(la)) / R + 180 + 360) % 360;
  return { alt: 90 - z / R, az };
}
function phaseOf(alt, az) { return alt >= 6 ? 'day' : alt >= -6 ? (az < 180 ? 'dawn' : 'dusk') : 'night'; }
function lerp(a,b,f){return a+(b-a)*f}
function cl(x,a,b){return Math.max(a,Math.min(b,x))}
function sm(x){x=cl(x,0,1);return x*x*(3-2*x)}
function mixc(A,B,f){return [lerp(A[0],B[0],f),lerp(A[1],B[1],f),lerp(A[2],B[2],f)]}
function over(t,ta,u,ua){var a=ta+ua*(1-ta);if(a<=0.0005)return [[0,0,0],0];return [[0,1,2].map(function(k){return (t[k]*ta+u[k]*ua*(1-ta))/a}),a]}
function rgba(c,a){return 'rgba('+Math.round(c[0])+','+Math.round(c[1])+','+Math.round(c[2])+','+(Math.max(0,Math.min(1,a))).toFixed(3)+')'}
var SUNC=[255,236,204],LOWC=[255,150,78],MIDC=[255,196,130],MOON=[160,182,255],SHADE=[62,54,116],DARK=[12,20,76];
function sunColor(al){return al<12?mixc(LOWC,MIDC,cl(al/12,0,1)):mixc(MIDC,SUNC,cl((al-12)/24,0,1))}
// one light for the whole scene, from the sun's height and compass direction. Below the horizon the same sun's opposite side is used for a moon.
function light(p){var al=p.alt,az=p.az,d=sm((al+6)/9),m=sm((-al-2)/8),n=1-sm((al+14)/14),up=Math.sin(Math.max(al,0)*Math.PI/180);
var lxs=cl((180-az)/90,-1,1),lx=lxs*(1-m)-lxs*0.8*m,sc=sunColor(al);
function face(s,k){var b=cl(s*lx*1.0,-1,1),dayO=b>=0?[sc,0.52*b*d*k]:[SHADE,0.42*(-b)*d*k],o=dayO,nd=[DARK,0.40*n*k],mo=b>0?[MOON,0.11*b*n*k]:[MOON,0];o=over(nd[0],nd[1],o[0],o[1]);o=over(mo[0],mo[1],o[0],o[1]);return rgba(o[0],o[1])}
var topD=over(DARK,0.40*n,sc,0.10*up*d),topM=over(MOON,0.07*n,topD[0],topD[1]);
var out={ph:phaseOf(al,az),alt:al,az:az,lx:lx,d:d,n:n};
out.fl=face(-1,1);out.fr=face(1,1);out.ft=rgba(topM[0],topM[1]);
// shadows: away from the light; length from the sun's height (long when low, short when high)
var dx=-lx,dy=0.12+0.14*Math.abs(lx),L=Math.hypot(dx,dy)||1;dx/=L;dy/=L;
var k=d>0.02?cl(0.9/Math.tan(Math.max(al,5)*Math.PI/180),1.25,4.2):2.2;
out.cdx=dx;out.cdy=dy;out.ca=Math.atan2(dy,dx)*180/Math.PI;out.ck=k;out.co=(0.7*d*(1-0.3*up)+0.4*n*(1-d)).toFixed(3);
out.shx=dx*10*Math.min(k,3.4);out.shy=6+dy*8*Math.min(k,3.4);out.so=(0.26*d+0.16*(1-d)).toFixed(3);
// floor: pour of light across the floor from the light's side
var warm=(1-sm((al-4)/30))*sm((al+7)/9),pa=(0.40*warm+0.14*up)*d,pc=sc;
var base=over(DARK,0.17*n,[0,0,0],0),near=over(pc,pa,base[0],base[1]),nearM=over(MOON,0.05*n*(1-d),near[0],near[1]),far=over(pc,pa*0.22,base[0],base[1]),farM=over(MOON,0.02*n,far[0],far[1]);
out.pn=nearM;out.pf=farM;out.dirx=lx;out.diry=0.8*(1-Math.abs(lx));
// people: lit side and shaded side
var pl=over(DARK,0.34*n,lx>0?SHADE:sc,Math.abs(lx)*0.26*d*(lx>0?1:0.9)),pr=over(DARK,0.34*n,lx>0?sc:SHADE,Math.abs(lx)*0.26*d*(lx>0?0.9:1));
var fr=lx>0?0.30*lx*d:0,fl=lx<0?0.30*-lx*d:0,top=over(MOON,0.12*n*Math.max(0,lx>0?1:0),[0,0,0],0);
out.pl=over(DARK,0.34*n,lx>0?SHADE:sc,Math.abs(lx)*0.5*d);out.pr=over(DARK,0.34*n,lx>0?sc:SHADE,Math.abs(lx)*0.5*d);
out.plw=over(MOON,0.12*n*(lx<0?-lx:0),lx>0?SHADE:sc,Math.abs(lx)*0.5*d);out.prw=over(MOON,0.12*n*(lx>0?lx:0),lx>0?sc:SHADE,Math.abs(lx)*0.5*d);out.wb=(1-0.27*n).toFixed(3);out.pl2=over(MOON,0.12*n*(lx<0?-lx:0),out.pl[0],out.pl[1]);out.pr2=over(MOON,0.12*n*(lx>0?lx:0),out.pr[0],out.pr[1]);
// faces: the same sun and shade but far less night darkening, so a face stays readable at the home zoom after dark
var fp=over(DARK,0.12*n,lx>0?SHADE:sc,Math.abs(lx)*0.5*d),fq=over(DARK,0.12*n,lx>0?sc:SHADE,Math.abs(lx)*0.5*d);out.pf0=over(MOON,0.05*n*(lx<0?-lx:0),fp[0],fp[1]);out.pf1=over(MOON,0.05*n*(lx>0?lx:0),fq[0],fq[1]);
// white cards: only a soft tint of the hour (peach, cream, amber, blue) and a shadow that leans away from the light; the words stay dark on a pale ground
var ctd=[sc,0.07*d*(0.5+0.5*warm)],ctn=over([96,110,190],0.15*n,ctd[0],ctd[1]);out.ct=rgba(ctn[0],ctn[1]);out.csdx=(dx*6).toFixed(1);out.csdy=(3.5+dy*5).toFixed(1);out.cso=(0.10+0.10*d).toFixed(3);
// lamp pools, Brain glow
out.po=cl((12-al)/22,0,1).toFixed(3);out.bo=(cl((10-al)/24,0,1)*0.9).toFixed(3);
// stage ground: warm at sunrise and sunset, cool at night
var D0=[251,247,238],D1=[242,235,220],W0=lx>=0?[250,214,200]:[248,208,168],W1=lx>=0?[238,190,176]:[236,176,132],N0=[66,74,122],N1=[40,46,88];
out.sx=cl(50-(az-180)/90*42,4,96).toFixed(1);out.sy=(8+(1-cl(al,0,70)/70)*34).toFixed(0);out.sg=rgba(sc,(0.5*warm+0.18)*d);var w=cl(warm*1.1,0,1)*d,A=mixc(D0,W0,w),B=mixc(D1,W1,w),nn=n;out.emp=rgba(mixc([154,141,121],[226,230,248],nn),1);out.s0=rgba(mixc(A,N0,nn),1);out.s1=rgba(mixc(B,N1,nn),1);
return out}
function tod(){var ms=window.__skyMs||Date.now(),h=window.__skyHome||clockHome(),p=sunPos(ms,h.lat,h.lon),o=light(p);o.ms=ms;return o}
function setStop(id,c,a){var e=document.getElementById(id);if(e){e.setAttribute('stop-color',rgba(c,1).replace(/,1.000\)$/,')').replace('rgba','rgb'));e.setAttribute('stop-opacity',a.toFixed(3))}}
function paint(){var body=document.body;var t=tod(),st=body.style;body.setAttribute('data-tod',t.ph);
var v={'--lt-l':t.fl,'--lt-r':t.fr,'--lt-t':t.ft,'--cdx':t.cdx.toFixed(3),'--cdy':t.cdy.toFixed(3),'--ca':t.ca.toFixed(1)+'deg','--ck':t.ck.toFixed(2),'--co':t.co,'--shx':t.shx.toFixed(1)+'px','--shy':t.shy.toFixed(1)+'px','--so':t.so,'--poolo':t.po,'--bgo':t.bo,'--s0':t.s0,'--wb':t.wb,'--emp':t.emp,'--sunx':t.sx+'%','--suny':t.sy+'px','--sg':t.sg,'--s1':t.s1,'--ctint':t.ct};
var c=skyAt(t.alt);v['--sky0']='rgb('+c.top+')';v['--sky1']='rgb('+c.foot+')';v['--tint']=c.glass.join(' ');
var wx=document.getElementById('lifesky');glass(t.alt,wx&&wx.dataset.wx);
for(var k in v)st.setProperty(k,v[k]);
setStop('pshade0',t.pl2[0],t.pl2[1]);setStop('pshade1',t.pr2[0],t.pr2[1]);setStop('pshadeF0',t.pf0[0],t.pf0[1]);setStop('pshadeF1',t.pf1[0],t.pf1[1]);setStop('pshadeW0',t.plw[0],t.plw[1]);setStop('pshadeW1',t.prw[0],t.prw[1]);setStop('gpour0',t.pn[0],t.pn[1]);setStop('gpour1',t.pf[0],t.pf[1]);
var g=document.getElementById('gpour'),hv=(document.getElementById('scene').getAttribute('data-home')||'-900 -600 1800 1200').split(' ').map(Number),cx=hv[0]+hv[2]/2,cy=hv[1]+hv[3]/2,R=hv[2]/2,ln=Math.hypot(t.dirx,t.diry)||1;
if(g){g.setAttribute('x1',(cx+t.dirx/ln*R).toFixed(0));g.setAttribute('y1',(cy+t.diry/ln*R*0.7).toFixed(0));g.setAttribute('x2',(cx-t.dirx/ln*R).toFixed(0));g.setAttribute('y2',(cy-t.diry/ln*R*0.7).toFixed(0))}
var cs=document.getElementById('cardshd');if(cs){cs.setAttribute('dx',t.csdx);cs.setAttribute('dy',t.csdy);cs.setAttribute('flood-opacity',t.cso)}body.setAttribute('data-sun-alt',t.alt.toFixed(1));body.setAttribute('data-sun-az',t.az.toFixed(0));
var e=null;if(e){if(t.alt<-6){e.style.display='none'}else{e.style.display='block';e.style.left=Math.max(4,Math.min(96,50-(t.az-180)/90*42))+'%';e.style.top=(8+(1-Math.max(0,Math.min(70,t.alt))/70)*34)+'px';e.setAttribute('data-ph',t.ph)}}}
window.__sunPos=sunPos;window.__skyAt=skyAt;window.__glass=glass;window.__glassAt=glassAt;window.__zoneHome=zoneHome;window.__clockHome=clockHome;window.__paint=function(){if(document.getElementById('scene'))paint()};setInterval(window.__paint,60000);
})();
