/* Chart data for any set of respondents. Inlined into explorer.html by src/build_explorer.py,
   and checked against the Python oracle in that script for many filter combinations.
   D = {opts:{colIndex:[answer strings]}, pos:{colIndex:position in a row}, rows:[[answer codes]]} */
function makeCompute(D){
  const col=(r,i)=>{const p=D.pos[i];if(p===undefined)return"";const c=r[p];return c<0?"":D.opts[i][c];};
  const r1=x=>Math.round(x*10)/10;
  const pct=(n,d)=>d?r1(100*n/d):0;
  const share=(rs,f)=>pct(rs.filter(f).length,rs.length);
  const dist=(rs,ci,gs)=>gs.map(g=>share(rs,r=>col(r,ci).startsWith(g)));
  const checked=(rs,ci)=>share(rs,r=>col(r,ci)!=="");
  const anyChecked=(rs,cis)=>share(rs,r=>cis.some(c=>col(r,c)!==""));
  const anyRaw=(rs,cis)=>rs.length?Math.round(100*rs.filter(r=>cis.some(c=>col(r,c)!=="")).length/rs.length):0;
  const ceil10=(v,floor)=>Math.max(floor,Math.ceil(v/10)*10);
  const range=(a,b)=>Array.from({length:b-a},(_,k)=>a+k);
  const hrows=(items,rs,floor)=>{
    const rr=items.map(([l,ci,c])=>Object.assign({label:l,v:checked(rs,ci)},c?{c}:{}));
    return [rr,ceil10(Math.max(0,...rr.map(x=>x.v)),floor)];
  };
  const CHANNELS=[["Own website",55],["Amazon",56],["Google Shopping",57],["Meta",58],["TikTok Shop",59],["Retail media networks",60],["B2B / wholesale portal",61],["Regional marketplaces",62]];
  /* display order, as in the published report */
  const CHANNEL_ORDER=[["Own website",55],["Meta",58],["Google Shopping",57],["B2B / wholesale portal",61],["Regional marketplaces",62],["Retail media networks",60],["Amazon",56],["TikTok Shop",59]];
  const notActive=v=>v===""||v==="Not active on this channel";
  return function compute(rs){
    const n=rs.length;
    const ready=r=>["Moderately ready","Very ready","Completely ready"].includes(col(r,18));
    const autoFeeds=r=>/^(Fully automated|Mostly automated)/.test(col(r,112));
    const confAi=r=>/^(Very confident|Completely confident)/.test(col(r,30));
    const agenticAny=r=>col(r,39).startsWith("Yes")||col(r,39).startsWith("No — but it's on our roadmap");
    const agenticDone=r=>col(r,39).startsWith("Yes — we've already made changes");
    const aeoAny=r=>col(r,38).startsWith("Yes");
    const aeoFormal=r=>col(r,38).startsWith("Yes — we have a formal");
    const leadAligned=r=>/^(Fully aligned|Mostly aligned)/.test(col(r,20));
    const leadFull=r=>col(r,20).startsWith("Fully aligned");
    const dataConf=r=>["Very confident","Completely confident"].includes(col(r,110));
    const auditSched=r=>col(r,114).startsWith("Yes — we conduct regular");
    const F={};
    F.gap={type:"dumbbell",rows:[
      {theme:"Growth readiness",hi:[share(rs,ready),"feel ready to grow"],lo:[share(rs,autoFeeds),"run mostly or fully automated feeds"]},
      {theme:"AI and product data",hi:[anyChecked(rs,range(22,30)),"use AI somewhere"],lo:[share(rs,confAi),"are confident their data meets AI targeting needs"]},
      {theme:"Agentic shopping",hi:[share(rs,agenticAny),"are planning, researching or acting"],lo:[share(rs,agenticDone),"have made real changes"]},
      {theme:"AI search",hi:[share(rs,aeoAny),"are optimizing for AI search in some way"],lo:[share(rs,aeoFormal),"have a formal AEO/GEO strategy"]},
      {theme:"Leadership",hi:[share(rs,leadAligned),"say leadership is aligned"],lo:[share(rs,leadFull),"have dedicated budget and ownership"]},
      {theme:"Product data quality",hi:[share(rs,dataConf),"are very or completely confident in their data"],lo:[share(rs,auditSched),"audit their feeds on a schedule"]}
    ]};
    const sec=items=>items.map(([l,ci,c])=>Object.assign({label:l,v:checked(rs,ci)},c?{c}:{}));
    const aiRows=[{group:"Back-end",note:anyRaw(rs,range(26,30))+"% use any"}]
      .concat(sec([["Product content generation",26],["Feed management and optimization",27],["Inventory and demand forecasting",28],["Dynamic pricing",29,"gap"]]))
      .concat([{group:"Customer-facing",note:anyRaw(rs,range(22,26))+"% use any"}])
      .concat(sec([["Recommendations and personalization",22],["Chatbot or AI customer service",24],["AI-assisted site search",23],["AI-assisted checkout or payments",25,"gap"]]))
      .concat([{group:"No AI"},{label:"Not using AI in ecommerce",v:checked(rs,21),c:"na"}]);
    F.ai={type:"hbar",max:ceil10(Math.max(...aiRows.map(x=>x.v||0)),60),keys:[{label:"AI use",c:"say"},{label:"Touches price or payment",c:"gap"},{label:"Not using AI",c:"na"}],rows:aiRows};
    const trustRow=ci=>{const hm=share(rs,r=>["High trust","Moderate trust"].includes(col(r,ci)));const lo=share(rs,r=>col(r,ci)==="Low trust");return [hm,lo,r1(100-hm-lo)];};
    F.trust={type:"stack",keys:[{label:"High or moderate trust",c:"say"},{label:"Low trust",c:"gap"},{label:"Don't use it or don't know",c:"na"}],rows:[
      {label:"AI-powered search results",v:trustRow(32)},{label:"AI product recommendations",v:trustRow(31)},{label:"AI customer service and chatbots",v:trustRow(33)},
      {label:"AI-assisted or agentic payments",v:trustRow(34)},{label:"AI-driven personalized pricing",v:trustRow(35)}]};
    F.ladders={type:"ladders",items:[
      {label:"Optimizing for AI search (AEO/GEO)",keys:[{label:"Never heard of it",c:"s1"},{label:"Not a priority",c:"s1"},{label:"On our radar",c:"s2"},{label:"Experimenting informally",c:"s3"},{label:"Formal strategy with time or budget",c:"s5"}],
       v:dist(rs,38,["I've never heard","No — and it's not","No — but it's on","Yes — we're optimizing informally","Yes — we have a formal"])},
      {label:"Preparing for agentic shopping",keys:[{label:"Not familiar with it",c:"s1"},{label:"No action taken",c:"s1"},{label:"On the roadmap",c:"s2"},{label:"Researching or piloting",c:"s3"},{label:"Already made changes",c:"s5"}],
       v:dist(rs,39,["I'm not familiar","No — we haven't taken","No — but it's on our roadmap","Yes — we're actively","Yes — we've already"])}]};
    F.organic={type:"stack",keys:[{label:"Increased",c:"say"},{label:"No change",c:"na"},{label:"Decreased",c:"gap"},{label:"Don't know",c:"hatch"}],rows:[{v:dist(rs,37,["Increased","No change","Decreased","I don't know"])}]};
    const conf=rs.filter(dataConf);
    const auditV=g=>g.length?[share(g,auditSched),share(g,r=>col(r,114).startsWith("Yes — we have done")),share(g,r=>col(r,114).startsWith("No")),share(g,r=>col(r,114)==="I don't know")]:[0,0,0,0];
    const arows=[{label:"All in this audience",n,v:auditV(rs)}];
    if(conf.length>=5)arows.push({label:"Very or completely confident in their product data",n:conf.length,v:auditV(conf)});
    F.audit={type:"stack",keys:[{label:"Audit on a schedule",c:"s4"},{label:"Audited, not regularly",c:"s2"},{label:"Never audited",c:"gap"},{label:"Don't know",c:"na"}],rows:arows};
    F.feeds={type:"stack",keys:[{label:"Entirely manual",c:"d1"},{label:"Mostly manual",c:"d2"},{label:"Partially automated",c:"d3"},{label:"Mostly automated",c:"d4"},{label:"Fully automated",c:"d5"}],
      rows:[{v:dist(rs,112,["Entirely manually","Mostly manual","Partially automated","Mostly automated","Fully automated"])}]};
    const hv=dist(rs,113,["Less than 2","2–5","6–10","11–20","More than 20","I don't know"]);
    const hl=[["Under 2"],["2–5"],["6–10"],["11–20","gap"],["20+","gap"],["Don't know","na"]];
    F.hours={type:"cols",max:ceil10(Math.max(...hv),30),keys:[{label:"Under a full day",c:"say"},{label:"11+ hours a week",c:"gap"},{label:"Don't know",c:"na"}],
      rows:hl.map(([label,c],k)=>Object.assign({label,v:hv[k]},c?{c}:{}))};
    const cc=rs.map(r=>CHANNELS.filter(([,ci])=>!notActive(col(r,ci))).length);
    const cd=range(0,9).map(k=>pct(cc.filter(c=>c===k).length,n));
    const four=Math.round(cd.slice(4).reduce((a,b)=>a+b,0));
    F.chancount={type:"cols",max:ceil10(Math.max(...cd),25),keys:[{label:"Four or more channels ("+four+"%)",c:"say"},{label:"Three or fewer",c:"na"}],
      rows:cd.map((v,k)=>Object.assign({label:String(k),v},k<4?{c:"na"}:{}))};
    const GROWN=["Grown slightly","Grown significantly"];
    F.channels={type:"sm2",cols:["Active on the channel","Grew revenue there"],rows:CHANNEL_ORDER.map(([label,ci])=>{
      const act=rs.filter(r=>!notActive(col(r,ci)));
      return {label,a:pct(act.length,n),b:act.length?share(act,r=>GROWN.includes(col(r,ci))):0};
    })};
    const av=dist(rs,63,["Below 50","50–60","61–70","71–80","Above 80","I don't know"]);
    F.abandon={type:"hbar",max:ceil10(Math.max(...av),50),keys:[{label:"Abandonment rate",c:"say"},{label:"Not tracked",c:"gap"}],
      rows:["Below 50%","50–60%","61–70%","71–80%","Above 80%","Don't know or don't track"].map((label,k)=>Object.assign({label,v:av[k]},label.startsWith("Don't")?{c:"gap"}:{}))};
    let [rr,mm]=hrows([["Poor mobile checkout",70],["Complex or lengthy checkout flow",67],["No buy now, pay later option",71],["Limited B2B payment options",68],["Missing local payment methods",66],["B2B approval chain friction",69],["Cross-border payment and currency limits",72],["None, checkout performs well",65,"na"]],rs,40);
    F.checkout={type:"hbar",max:mm,rows:rr};
    F.integ={type:"stack",keys:[{label:"No or not sure",c:"v0"},{label:"Yes, slightly",c:"v1"},{label:"Yes, moderately",c:"v2"},{label:"Yes, very",c:"v3"},{label:"Yes, extremely",c:"v4"}],
      rows:[{v:dist(rs,100,["No / Not sure","Yes — slightly","Yes — moderately","Yes — very","Yes — extremely"])}]};
    [rr,mm]=hrows([["Data migration",101],["Integrations and compatibility",103],["Budget and hidden costs",107],["SEO and organic traffic",102],["Timeline and project management",106],["Team training and adoption",105],["Design or theme rebuild",104],["Vendor or agency management",108]],rs,80);
    F.migration={type:"hbar",max:mm,rows:rr};
    F.lead={type:"stack",keys:[{label:"Fully aligned, with budget and ownership",c:"say"},{label:"Mostly aligned, investment lags",c:"gap"},{label:"Somewhat aligned",c:"s2"},{label:"Not aligned",c:"na"}],
      rows:[{v:dist(rs,20,["Fully aligned","Mostly aligned","Somewhat aligned","Not aligned"])}]};
    [rr,mm]=hrows([["Paid social",42],["AI personalization and recommendations",45],["Google Shopping / Performance Max",43],["Product data and feed management",48,"gap"],["Retail media",41],["Checkout and payment optimization",46],["Marketplace expansion",44],["International expansion",50],["Returns and logistics",47],["Headless or composable architecture",49]],rs,60);
    F.invest={type:"hbar",max:mm,keys:[{label:"Planned increase",c:"say"},{label:"Product data and feeds",c:"gap"}],rows:rr};
    return F;
  };
}
if(typeof module!=="undefined")module.exports=makeCompute;
