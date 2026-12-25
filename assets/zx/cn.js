/* options.zxcapitalgroup.com: nine ETFs with listed options in Shanghai and Shenzhen. The page itself is opt.js. */
(function(){
const U=[['510050','上证50'],['510300','沪深300·沪'],['510500','中证500·沪'],['588000','科创50·华夏'],['588080','科创50·易方达'],['159901','深证100'],['159915','创业板'],['159919','沪深300·深'],['159922','中证500·深']];
const f=(v,d)=>v==null||isNaN(v)?'—':Number(v).toFixed(d),P=v=>f(v*100,1)+'%';
let idx=null,L=[],R={},J={};
const pctl=a=>a.length>=10?a.filter(x=>x<a[a.length-1]).length/(a.length-1)*100:null;
function build(){L=U.map(([id,name])=>{const u=(idx.underlyings||[]).find(x=>x.code===id)||{},m=J[id]&&J[id]._meta.spot||u.spot||{},s=u.ivSeries||[],ser=[1,2].map(i=>s.map(x=>x[i]).filter(x=>x!=null));
 return {id,name,spot:m.price,chg:m.prevClose?(m.price/m.prevClose-1)*100:null,ser,iv:ser.map(a=>a.length?a[a.length-1]:null),pct:ser.map(pctl),line:ser.map(a=>a.slice(-120))}})}
const bj=()=>new Date(Date.now()+288e5);
function phase(){const d=bj(),w=d.getUTCDay(),m=d.getUTCHours()*60+d.getUTCMinutes();if(w===0||w===6)return 'closed';if(m>=555&&m<570)return 'pre';if((m>=570&&m<690)||(m>=780&&m<900))return 'open';if(m>=690&&m<780)return 'lunch';return 'closed'}
function next(){const a=[];for(let t=570;t<=690;t+=10)a.push(t);for(let t=780;t<=890;t+=10)a.push(t);a.push(905);const n=bj(),w=n.getUTCDay(),m=n.getUTCHours()*60+n.getUTCMinutes();
 for(let i=0;i<8;i++){const d=(w+i)%7;if(d===0||d===6)continue;for(const s of a)if(i>0||s>m)return (i===0?'':i===1?'明天 ':'周'+'日一二三四五六'[d]+' ')+String(Math.floor(s/60)).padStart(2,'0')+':'+String(s%60).padStart(2,'0')}return ''}
const stamp=()=>idx?+idx.updated.slice(5,7)+'/'+ +idx.updated.slice(8,10)+' '+idx.updated.slice(11,16):'';
Opt({isCn:true,title:'A股期权',host:'options.zxcapitalgroup.com',key:'zx-opt-v4',oldKey:'zx-opt-v3',drop:['sortChain','sortPick','expiry'],mult:10000,r:.018,cap:40,wide:5,
 defaults:{view:'chain',under:'510300',type:'P',margin:'cash',uplift:.1,px:'bid',fDelta:.3,days:'10-70',oi:'500',per:'2',mny:'otm',coi:'0',ivk:'atm',sortPick:['yld',-1],sortChain:['strike',-1],sortIv:['rel',-1]},
 put:'认沽',call:'认购',bidName:'买一价',ba:'买一 / 卖一',marginName:'交易所保证金',downs:[-15,-10,-5,0,5],ups:[-5,0,5,10,15],
 fp:v=>f(v,3),fk:k=>f(k,k<10?(Math.round(k*1000)%10?3:2):0),fo:(v,l)=>f(v,4),money:v=>v==null||isNaN(v)?'—':Math.round(v).toLocaleString('en-US')+' 元',exp:e=>+e.slice(5,7)+'月'+ +e.slice(8,10)+'日',
 chip:e=>+e.slice(5,7)+'月',
 fee:()=>0,margin:(o,S)=>(o.isPut?Math.min(o.px+Math.max(.12*o.spot-o.otm,.07*o.K),o.K):o.px+Math.max(.12*o.spot-o.otm,.07*o.spot))*(1+S.uplift),
 tips:{exp:'到期月的第四个星期三，天数是日历日。',yld:'年化 = 时间价值 ÷ 占用资金 × 365 ÷ 剩余天数。\n只算标的不动、拿到到期能落袋的部分。\n灰色的行报价不全，只供参考。',cush:'标的跌（卖认购是涨）超过这个幅度，才开始亏钱。',prob:'到期被行权的概率，用 Delta 近似。',prem:'卖出一张收到的钱 = 成交价 × 10000。',mgn:'卖出一张要占用的钱，随上面的“资金”变。',ba:'直接卖出，成交在买一价附近。\n价差超过 5% 标黄，说明流动性差。',iv:'隐含波动率，由中间价反推。\n越高期权越贵，卖方收得多，风险也大。',oi:'未平仓的张数，下面是今天的成交。'},
 list:()=>idx?L:[],rows:id=>R[id]||null,ready:()=>[Object.keys(R).length,U.length],ensure:()=>null,scope:()=>true,
 options:()=>U.map(u=>'<option value="'+u[0]+'">'+u[1]+' '+u[0]+'</option>').join(''),
 defExp:E=>E.find(e=>e.days>=15)||E[0],
 tile:(t,i)=>'IV '+(t.iv[i]?P(t.iv[i]):'—')+(t.pct[i]==null?'':'<span class="'+(t.pct[i]>=70?'h':'')+'">分位 '+f(t.pct[i],0)+'%</span>'),
 lead:(L,S)=>{const i=S.type==='P'?0:1,a=L.filter(t=>t.iv[i]),h=a.filter(t=>t.pct[i]!=null).sort((x,y)=>y.pct[i]-x.pct[i])[0];return '卖一张期权能收多少、离亏钱多远、多大可能被行权。9 只 ETF 近月平值'+(i?'认购':'认沽')+'平均 IV '+P(a.reduce((s,t)=>s+t.iv[i],0)/a.length)+(!h?'。':h.pct[i]<60?'，和各自的历史比都不算贵，分位最高的是'+h.name+'，也只有 '+f(h.pct[i],0)+'%。':'，和自己的历史比，现在最贵的是'+h.name+'，IV '+P(h.iv[i])+'，高过 '+f(h.pct[i],0)+'% 的交易日。')},
 note:(t,S,E)=>{const i=S.type==='P'?0:1;return t.name+' ETF，代码 '+t.id+'，'+E.length+' 个到期月。'+(t.iv[i]?'近月平值 IV '+P(t.iv[i])+(t.pct[i]==null?'':'，在 '+t.ser[i].length+' 个交易日里排在 '+f(t.pct[i],0)+'% 的位置')+'。':'')},
 formula:(r,S)=>S.margin==='cash'?(r.isPut?'占用 = 行权价 '+r.strike+' × 10000 = ':'占用（备兑）= 标的价 '+f(r.spot,3)+' × 10000 = ')+Math.round(r.margin).toLocaleString('en-US')+' 元':'虚值额 '+f(r.otm,4)+'<br>每份 = '+(r.isPut?'min(':'')+f(r.px,4)+' + max(12% × '+f(r.spot,3)+' − '+f(r.otm,4)+'，7% × '+(r.isPut?r.strike:f(r.spot,3))+')'+(r.isPut?'，'+r.strike+')':'')+'<br>再加券商上浮 '+Math.round(S.uplift*100)+'%，每张 '+Math.round(r.margin).toLocaleString('en-US')+' 元',
 ivShare:r=>r.v.rel==null?'':'分位 '+f(r.v.rel,0)+'%',
 iv:(S,h)=>{const i=S.type==='P'?0:1,T=S.type,M=new Map();Object.values(R).forEach(a=>a.forEach(c=>{if(c.type===T&&!M.has(c.expiry.slice(0,7)))M.set(c.expiry.slice(0,7),c.days)}));const E=[...M].sort((a,b)=>a[1]-b[1]).slice(0,4);
  return {note:'IV 分位是现在的 IV 高过历史上多少交易日，越高说明期权越贵，对卖方越有利。右边几列是各到期月的'+(S.ivk==='atm'?'平值':'虚值 5%')+'合约。点一行看它的期权链。',
   cols:[['name','标的'],['iv','当前 IV','最近一个还剩 15 天以上的到期月，平值合约的 IV。'],['rel','IV 分位','现在的 IV 高过历史上百分之多少的交易日。'],['rg','历史区间','',1],['ln','近 120 日走势','',1]].concat(E.map(([k,d])=>['m'+k,+k.slice(5)+'月','还有 '+d+' 天'])),
   rows:L.map(t=>{const a=t.ser[i],o={id:t.id,v:{name:t.name,iv:t.iv[i],rel:t.pct[i]},h:{name:'<b>'+t.name+'</b><small>'+t.id+'</small>',iv:t.iv[i]?'<b>'+P(t.iv[i])+'</b>':'—',rel:t.pct[i]==null?'累积中':'<span class="yb"><b>'+f(t.pct[i],0)+'%</b><i class="p2" style="width:'+Math.max(1,t.pct[i])+'%"></i></span>',rg:a.length>=10?f(Math.min(...a)*100,1)+'–'+f(Math.max(...a)*100,1)+'%':'—',ln:h.line(t.line[i],150,30)}};
    E.forEach(([k])=>{const x=S.ivk==='atm'?t.spot:t.spot*(T==='P'?.95:1.05),c=(R[t.id]||[]).filter(c=>c.type===T&&c.expiry.startsWith(k)&&c.iv&&!c.bad).sort((a,b)=>Math.abs(a.strike-x)-Math.abs(b.strike-x))[0];o.v['m'+k]=c?c.iv:null;o.h['m'+k]=c?P(c.iv)+'<small>'+f(c.strike,3)+'</small>':'—'});return o})}},
 stamp,live:()=>phase()!=='closed',
 status:()=>{const p=phase(),u=idx&&Date.parse(idx.updated),m=u?Math.round((Date.now()-u)/6e4):0,late=p==='open'&&m>35;return {on:p==='open',old:late,a:{open:'交易中',pre:'集合竞价',lunch:'午间休市',closed:'已收盘'}[p],t:u?stamp()+(m<1?'，刚刚':m<60?'，'+m+' 分钟前':'')+(late?'，有延迟':''):'',next:next()+'（北京时间）'}},
 load:async(get,force,S,show)=>{const j=await get('data/index.json'),c=!idx||idx.updated!==j.updated;idx=j;build();show();if(!c&&!force&&Object.keys(R).length===U.length)return '';
  let bad=0;await Promise.all(U.map(u=>get('data/'+u[0]+'.json').then(d=>{J[u[0]]=d;R[u[0]]=(d.contracts||[]).filter(x=>x.expiry).map(x=>({id:u[0],code:x.code,expiry:x.expiry,days:x.days,type:x.type,strike:x.strike,bid:x.bid,ask:x.ask,volume:x.volume,openInterest:x.openInterest,iv:x.iv,delta:x.delta,bad:x.illiq,adj:/A\d*$/.test((x.name||'').replace(/\s/g,''))}))},()=>{bad++})));build();return bad?bad+' 只标的没有读到，稍后自动重试。':''}
})})();
