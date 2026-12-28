'use strict'
/* What the real body sees and where it would walk, on the game's own blocks but without a game.   node lab/mate_eyes.js FOLDER/node_modules */
const path=require('path'), {createRequire}=require('module'), r=createRequire(path.resolve(process.argv[2],'x.js'))
const {Vec3}=r('vec3'), R=r('prismarine-registry')('26.1.2'), Chunk=r('prismarine-chunk')(R), World=r('prismarine-world')(R), Block=r('prismarine-block')(R), Item=r('prismarine-item')(R), EE=require('events')
const {Real}=require('../addons/mate/body/real.js')
const id=n=>R.blocksByName[n].defaultState??R.blocksByName[n].minStateId, w=new World(null).sync
for(let cx=-4;cx<4;cx++)for(let cz=-4;cz<4;cz++){const c=new Chunk({minY:-64,worldHeight:384});for(let x=0;x<16;x++)for(let z=0;z<16;z++)for(let y=30;y<=64;y++)c.setBlockStateId(new Vec3(x,y,z),id(y===64?'grass_block':y>60?'dirt':'stone'));w.setColumn(cx,cz,c)}
const put=(x,y,z,n)=>w.setBlockStateId(new Vec3(x,y,z),id(n))
for(let y=65;y<70;y++)put(8,y,3,'oak_log'); for(let a=-2;a<=2;a++)for(let b=-2;b<=2;b++)if(a||b)for(const y of[68,69])put(8+a,y,3+b,'oak_leaves')
for(let y=65;y<68;y++)put(-4,y,0,'spruce_log')                     // a post without leaves: built
put(12,55,-6,'iron_ore');put(13,55,-6,'lava');put(20,50,4,'deepslate_iron_ore');put(3,65,0,'oak_planks');put(3,66,0,'oak_planks')
const b=Object.assign(new EE(),{_client:new EE(),registry:R,world:w,entities:{},players:{},username:'T',game:{minY:-64,height:384},health:20,food:20,oxygenLevel:20,time:{timeOfDay:1000,age:1000},entity:{position:new Vec3(.5,65,.5),metadata:[0],onGround:true,isInWater:false},inventory:{items:()=>b.bag||[],emptySlotCount:()=>30},clearControlStates(){},setControlState(){},look(){},blockAt(p){const c=Block.fromStateId(w.getBlockStateId(p),0);c.position=p;return c},
 findBlocks({matching,maxDistance,count}){const o=[],m=new Set(matching),q=b.entity.position.floored();for(let x=-maxDistance;x<=maxDistance;x++)for(let z=-maxDistance;z<=maxDistance;z++)for(let y=-20;y<=20;y++){const p=q.offset(x,y,z),s=w.getBlockStateId(p);if(s&&m.has(R.blocksByStateId[s].id))o.push(p)}return o.sort((a,c)=>a.distanceTo(q)-c.distanceTo(q)).slice(0,count)}})
w.on('blockUpdate',(o,n)=>b.emit('blockUpdate',o,n))          // as the library does
const me=new Real(b,Vec3), say=(n,ok,x)=>{if(!ok)process.exitCode=1;console.log(ok?'PASS':'FAIL',n,x===undefined?'':JSON.stringify(x).slice(0,230))}
let t=Date.now(); const s=me.look(); say('stands on grass, sees the sky, by day',s.sky&&!s.night&&s.ways.length===4&&s.me.y===65,[s.me,Date.now()-t+' ms'])
say('tree yes, post no',(q=>q&&q.x===8)(me.find('log')),me.find('log'))
const iron=me.find('iron_ore'); say('iron beside lava is left alone, the other is found',iron&&iron.x===20,iron)
t=Date.now(); const way=me.route({touch:iron}); say('a way to iron 15 deep',way&&way.length>10,way&&{steps:way.length,digs:way.filter(a=>a.do==='dig').length,part:way.part,ms:Date.now()-t})
if(way){let p=me.me,bad=[];for(const a of way.filter(a=>a.do==='step')){if(Math.abs(a.to.x-p.x)+Math.abs(a.to.z-p.z)!==1||a.to.y-p.y>1||p.y-a.to.y>3)bad.push([p,a.to]);p=a.to}say('only single steps, one up, three down',!bad.length,bad);say('no planks dug',!way.some(a=>a.do==='dig'&&a.at.x===3&&a.at.z===0&&a.at.y>64));say('never straight down',!way.some(a=>a.do==='dig'&&a.at.x===0&&a.at.z===0&&a.at.y<65))}
t=Date.now(); const deep=me.route({near:{x:30,y:65,z:25},within:3}); say('a walk of 35 without digging',deep&&!deep.some(a=>a.do==='dig'),{n:deep?.length,ms:Date.now()-t})
b.bag=[Object.assign(new Item(R.itemsByName.oak_log.id,3),{slot:36}),Object.assign(new Item(R.itemsByName.birch_planks.id,3),{slot:37}),Object.assign(new Item(R.itemsByName.iron_pickaxe.id,1),{slot:38})]; me.counted=-1
say('bag in plain names, iron pickaxe counts as a stone one',me.bag.log===3&&me.bag.planks===3&&me.tool()==='stone_pickaxe',[me.bag,me.left])
const f=me.fit(b.blockAt(new Vec3(20,50,4))); say('takes the pickaxe for ore, and as long as the game does',f.item?.name==='iron_pickaxe'&&f.takes===23,[f.item?.name,f.takes]); say('refuses planks',me.begin({do:'dig',at:{x:3,y:65,z:0}}).why==='it looks built'); say('report',me.report().blocks.length>1,me.report())
put(1,65,-1,'poppy'); say('a table stands on the ground, not in the air and not in a flower',me.fits({x:1,y:65,z:0})&&!me.fits({x:0,y:70,z:0})&&!me.fits({x:1,y:65,z:-1}))
me.heading=0; const on=me.further('log'), down=me.further('iron_ore'); say('none near: it goes on over the ground for wood, and deeper for ore',on[0].x===40&&on[0].y===65&&down[0].y===45,[on[0],down[0]])
put(-6,64,0,'water'); put(-6,63,0,'iron_ore'); put(-9,64,-9,'iron_ore'); me.seen={}; b.entity.position=new Vec3(-5.5,65,-.5); me.place(); say('dry ore a little further away before ore under water',(q=>q&&q.x===-9)(me.find('iron_ore')),me.find('iron_ore'))
const flat=(x,z)=>({do:'step',to:{x,y:65,z}}); for(let x=20;x<34;x++)for(let z=20;z<30;z++){put(x,64,z,'stone');for(const y of [65,66,67])put(x,y,z,'air')}
me.seen={}; b.entity.position=new Vec3(20.5,65,20.5); me.place(); const zig=[]; for(let i=1;i<5;i++){zig.push(flat(20+i,19+i),flat(20+i,20+i))}
say('steps over open ground become one straight run',me.run(zig)===7,me.run(zig))
put(23,64,23,'air'); put(23,63,23,'air'); me.seen={}; me.place(); say('but not over a hole',me.run(zig)<=4,me.run(zig)); put(23,64,23,'stone')
put(23,64,24,'lava'); me.seen={}; me.place(); say('and not beside lava',me.run(zig)<=4,me.run(zig)); put(23,64,24,'stone'); me.seen={}; me.place()
say('and not past somebody who bites',me.run(zig,[{x:23,y:65,z:23,r:2}])<=3,me.run(zig,[{x:23,y:65,z:23,r:2}]))
const on2=(x,y)=>({do:'step',to:{x,y,z:25}}), hill=[on2(21,65),on2(22,66),on2(23,66),on2(24,65),on2(25,65)]; put(22,65,25,'stone'); put(23,65,25,'stone'); for(const x of [21,22,23]) put(x,68,25,'air')
b.entity.position=new Vec3(20.5,65,25.5); me.seen={}; me.place(); say('it runs over a small hill without stopping',me.run(hill)===4,me.run(hill))
put(21,67,25,'stone'); me.seen={}; me.place(); say('but not where it would hit its head',me.run(hill)===0,me.run(hill)); put(21,67,25,'air')
put(25,64,25,'air'); put(25,63,25,'air'); me.seen={}; me.place(); say('and it does not run off an edge',me.run(hill)<=2,me.run(hill))
for(const y of [65,66,67]) put(30,y,25,'water'); put(30,68,25,'stone'); b.entity.position=new Vec3(30.5,65,25.5); me.seen={}; me.place()
say('under water it swims up while there is room',me.ways(me.me).some(w=>w.up),0); b.entity.position=new Vec3(30.5,66,25.5); me.place(); say('and not against the rock over its head',!me.ways(me.me).some(w=>w.up),0)
put(5,60,-5,'lava'); b.entity.position=new Vec3(.5,65,.5); me.place(); for(const [k,far] of [['iron_ore',48],['log',80],['water',20],['lava',12]]){
  const q=b.entity.position.floored(), slow=[]; for(let x=-64;x<64;x++)for(let z=-64;z<64;z++)for(let y=20;y<80;y++){const d=Math.hypot(x-q.x,y-q.y,z-q.z);if(d<=far&&R.blocksByStateId[w.getBlockStateId(new Vec3(x,y,z))]&&me.ids[k].includes(R.blocksByStateId[w.getBlockStateId(new Vec3(x,y,z))].id))slow.push(x+','+y+','+z)}
  const quick=me.near(k).map(p=>me.key(p)); say('remembers every '+k+' where it is',slow.length>0&&JSON.stringify(slow.sort())===JSON.stringify(quick.sort()),[slow.length,quick.length]) }
put(5,60,5,'iron_ore'); say('and sees a new one',me.near('iron_ore').some(p=>p.x===5&&p.y===60)); put(5,60,5,'stone'); say('and one that is gone',!me.near('iron_ore').some(p=>p.x===5&&p.y===60))
me.map.clear(); t=performance.now(); me.near('log'); const once=performance.now()-t; t=performance.now(); me.near('log'); say('the first look costs, the next ones do not',performance.now()-t<5,[+once.toFixed(1),+(performance.now()-t).toFixed(1)])
for(let x=-40;x<-20;x++)for(let z=-8;z<8;z++)for(let y=65;y<69;y++)put(x,y,z,'air'); for(let x=-33;x<-29;x++)for(let z=-3;z<4;z++){for(const y of [62,63,64])put(x,y,z,'air')}
const pit=(fast)=>{b.entity.position=new Vec3(-24.5,65,.5); me.place(); const t=performance.now(), w=me.route({near:{x:-38,y:65,z:0},within:1},[],fast), at=[{x:-25,y:65,z:0},...(w||[]).filter(a=>a.do==='step').map(a=>a.to)]; return {steps:at.length-1,ups:at.filter((c,i)=>i&&c.y!==at[i-1].y).length,ms:Math.round(performance.now()-t)}}
const slow=pit(false), quick=pit(true); say('running after him it goes round a pit instead of through it',quick.steps>0&&quick.ups===0,[slow,quick])
b.entity.position=new Vec3(20.5,65,-20.5); me.place(); t=performance.now(); const far40=me.route({near:{x:-20,y:65,z:20},within:3},[],true); say('and still thinks quickly over 60 blocks',far40&&performance.now()-t<250,{steps:far40?.length,part:far40?.part,ms:Math.round(performance.now()-t)})
for(let x=-52;x<-45;x++)for(let z=-25;z<-18;z++){for(const y of [70,71])put(x,y,z,'oak_leaves')} for(let y=65;y<71;y++)put(-49,y,-22,'oak_log')
b.entity.position=new Vec3(-48.5,72,-20.5); me.seen={}; me.place(); const out=me.route({near:{x:-30,y:65,z:-10},within:2}); say('out of a treetop through its leaves',out&&!out.part&&out.some(a=>a.do==='step')&&out.filter(a=>a.do==='dig').length<=3,{part:out?.part,digs:out?.filter(a=>a.do==='dig').map(a=>me.key(a.at)),low:out?.filter(a=>a.do==='step').map(a=>a.to.y).join(' ')})
{ const m=me.me, keep=me.all; me.all=()=>[{x:m.x+1,y:m.y-15,z:m.z}]; me.is=()=>true; const deep=me.find('dirt'), ore=me.find('stone'); me.all=()=>[{x:m.x+1,y:m.y-15,z:m.z},{x:m.x+20,y:m.y-1,z:m.z}]; const far=me.find('dirt'); me.all=keep; delete me.is
say('dirt deep in the rock is not looked at, stone is',!deep&&ore&&far?.x===m.x+20,{deep,far}) }
put(-49,71,-26,'oak_leaves'); say('under its feet it digs leaves over firm ground, and nothing else',me.leafy({x:-46,y:70,z:-19})&&!me.leafy({x:-46,y:64,z:-19}),[me.leafy({x:-46,y:70,z:-19}),me.leafy({x:-46,y:64,z:-19})])
const full=(n,o)=>{const k=R.blocksByName[n];for(let i=k.minStateId;i<=k.maxStateId;i++){const p=Block.fromStateId(i,0).getProperties();if(Object.entries(o).every(([a,v])=>String(p[a])===String(v)))return i}}
// ---- the evening: a house on the game's own blocks, and animals that belong to somebody
{ const {Home}=require('../addons/mate/body/home.js'), h=new Home(b,Vec3), go=(x,y,z)=>{b.entity.position=new Vec3(x+.5,y,z+.5);h.seen={};h.checked=-99;h.place()}
  const build=(o={})=>{for(let k=0;k<4;k++)for(const a of h.missing()){const p=new Vec3(a.at.x,a.at.y,a.at.z);if(a.do==='dig')w.setBlockStateId(p,0);else if(a.what==='door'){w.setBlockStateId(p,full('oak_door',{half:'lower',open:false}));w.setBlockStateId(p.offset(0,1,0),full('oak_door',{half:'upper',open:false}))}else put(p.x,p.y,p.z,a.what||'cobblestone')}}
  go(44,65,44); h.house=h.site(h.me); say('a house has room in a meadow',!!h.house,h.house); const need=h.missing(); build(); const st=h.stand(), door=h.spot(h.house,[3,0]); go(st.x,st.y,st.z)
  say('built, nothing is missing and it is closed',!h.missing().length&&h.housed(),{blocks:need.length,left:h.missing().length}); say('its own walls are not for digging',!h.may(...Object.values(h.spot(h.house,[-1,0])))&&!h.begin({do:'dig',at:h.spot(h.house,[-1,0])}).ok&&h.begin({do:'dig',at:h.spot(h.house,[-1,0])}).done)
  for(const [half,y] of [['lower',0],['upper',1]])w.setBlockStateId(new Vec3(door.x,door.y+y,door.z),full('oak_door',{half,open:true})); h.checked=-99; say('with the door open it is not',!h.housed()&&h.open(door.x,door.y,door.z)); for(const [half,y] of [['lower',0],['upper',1]])w.setBlockStateId(new Vec3(door.x,door.y+y,door.z),full('oak_door',{half,open:false}))
  { const c=h.spot(h.house,[0,0]); put(c.x,c.y,c.z,'chest'); h.checked=-99; const his=h.missing().length===0&&h.housed(); put(c.x,c.y,c.z,'cobblestone'); h.placed.add(h.key(c)); const own=h.missing(); put(c.x,c.y,c.z,'air'); h.placed.delete(h.key(c)); say('a chest he puts into the house stays there, and it is still closed; its own cobblestone goes',his&&own.length===1&&own[0].do==='dig',[his,own]) }
  const wall=h.spot(h.house,[1,2]); put(wall.x,wall.y,wall.z,'air'); h.checked=-99; say('nor with a hole in the wall',!h.housed()&&h.missing().length===1,h.missing()); put(wall.x,wall.y,wall.z,'cobblestone')
  const way=h.route({near:h.doorstep(),within:.5}); say('out through the door, and through nothing else',way?.some(a=>a.do==='door')&&!way.some(a=>a.do==='dig'),way);
  { const was=h.house, m={x:20,y:65,z:20}, S=[[1,0],[-1,0],[0,1],[0,-1]]; h.house=null; go(20,65,20); for(const[a,c]of S)for(const y of[65,66])put(20+a,y,20+c,'cobblestone')          // four walls in a meadow: how does the roof hold
    const one=h.look().open; put(one[0].x,one[0].y,one[0].z,'cobblestone'); const two=h.look().open; put(two[0].x,two[0].y,two[0].z,'cobblestone')
    say('a roof over its head in the open: first something to hold on to, then the roof',one.length===1&&one[0].y===67&&h.key(one[0])!=='20,67,20'&&h.key(two[0])==='20,67,20'&&!h.look().open.length,[one,two])
    for(const[a,c]of S)for(const y of[65,66,67])put(20+a,y,20+c,'air'); put(20,67,20,'air'); h.house=was; const st=h.stand(); go(st.x,st.y,st.z) }
  const old=h.house; h.house=null; const q=h.spot(old,[1,0]); say('no house where somebody has built',h.price(old)===Infinity); h.house=old
  { go(28,65,-12); b.players={u:{username:'He',entity:{position:new Vec3(30.5,65,-9.5)}}}; put(31,65,-10,'chest'); put(29,65,-10,'chest'); h.seen={}; const two=h.hisChest(); put(29,65,-10,'air'); put(32,65,-10,'chest'); h.seen={}; say('of two chests beside him it takes neither, a big one is one',two?.two===true&&h.hisChest()?.x===31,[two,h.hisChest()]); b.players={} }
  // animals: 26 blocks from everything that was built
  for(let x=-64;x<-36;x++)for(let z=36;z<64;z++){put(x,64,z,'grass_block');for(const y of [65,66,67])put(x,y,z,'air')}
  go(-50,65,50); let n=0; const cow=(x,z,meta={},more={})=>{const m=[];for(const [k,v] of Object.entries(meta))m[h[k]]=v;b.entities={1:{id:++n,name:'cow',position:new Vec3(x+.5,65,z+.5),metadata:m,equipment:[],passengers:[],...more}};return h.prey('meat')}
  say('a cow in the open is meat',cow(-46,50)?.id===n); say('one with a name is not',!cow(-46,50,{called:'Bella'})&&h.called>0); say('nor a calf',!cow(-46,50,{young:true})&&h.young>0); h.led.add(n+1); say('nor one on a lead',!cow(-46,50)); say('nor a wolf',!cow(-46,50,{},{name:'wolf'}))
  for(let k=-3;k<=3;k++)for(const [x,z] of [[k,-3],[k,3],[-3,k],[3,k]])put(-46+x,65,50+z,'oak_fence'); h.seen={}; say('nor one inside a fence',!cow(-46,50)); say('but the one outside of it, far from it, is',h.kept({x:-46,y:65,z:50})&&!h.kept({x:30,y:65,z:-50}))
  b.entities={} }
// ---- building: what he looks at, and what is a thing and what is ground, on the game's own blocks
{ const {Home}=require('../addons/mate/body/home.js'), shapes=require('../addons/mate/body/shapes.js'), h=new Home(b,Vec3), at=(x,y,z)=>{b.entity.position=new Vec3(x+.5,y,z+.5);h.seen={};h.place()}
  for(let x=-64;x<-20;x++)for(let z=20;z<64;z++){put(x,64,z,'grass_block');for(let y=65;y<74;y++)put(x,y,z,'air')}
  const eyes=(yaw,pitch,x=-40,z=40)=>{b.players={u:{username:'He',entity:{position:new Vec3(x+.5,65,z+.5),yaw:0,headYaw:yaw,pitch}}};return h.gaze()}          // the library: yaw 0 is north, to the left is more; looking down is less than 0
  at(-45,65,40); for(let y=65;y<68;y++)put(-40,y,30,'oak_planks')
  let g=eyes(0,-.05); say('sees the post he looks at, and the free place before it',g.at?.x===-40&&g.at.z===30&&g.free.z===31&&g.way[1]===-1,g)
  g=eyes(-Math.PI/2,-.2); say('and the ground to the east, with the head and not with the body',g.at?.y===64&&g.free.y===65&&g.at.x>-36&&g.at.z===40&&g.way[0]===1,g); say('into the sky he looks at nothing',!eyes(0,1).at)
  // a hut on grass: floor in the ground, walls, a door, a roof with stairs, a torch
  const hut=new Map(), set=(x,y,z,n,st)=>{hut.set(x+','+y+','+z,n);w.setBlockStateId(new Vec3(x,y,z),st??id(n))}
  for(let x=0;x<5;x++)for(let z=0;z<5;z++){if(x%4===0||z%4===0)for(let y=65;y<68;y++)if(!(x===2&&z===0&&y<67))set(-60+x,y,24+z,y===65?'cobblestone':'oak_planks');set(-60+x,68,24+z,x===0?'oak_stairs':'spruce_planks')}
  set(-58,65,24,'oak_door',full('oak_door',{half:'lower',open:false}));set(-58,66,24,'oak_door',full('oak_door',{half:'upper',open:false}));set(-59,65,25,'torch')
  const seen=shapes.scan(h,{x:-60,y:66,z:25}), names=k=>seen.filter(c=>c.name===k).length; say('the hut is the hut, without the meadow under it',seen.length===hut.size&&!seen.some(c=>c.y<65),[seen.length,hut.size])
  const c=shapes.copy(seen); say('its copy has the woods it is made of, one door, and says what it cannot copy',['cobblestone','oak_planks','spruce_planks'].every(n=>c.cells.filter(q=>q.of===n).length>=names(n))&&c.cells.filter(q=>q.of==='door').length===1&&c.left.includes('torch')&&c.left.includes('oak_stairs'),[...new Set(c.cells.map(q=>q.of)),c.left])
  const roof=shapes.part(seen,'roof'); say('the roof is the top of it',roof.length===25&&roof.every(q=>q.y===68),roof.length)
  for(let x=-30;x<-26;x++)for(let z=20;z<64;z++){put(x,64,z,'water')} const br=shapes.bridge(h,{a:{x:-33,y:65,z:40},way:[1,0],wide:2,of:'oak_planks'}); say('a bridge goes over all the water',[-30,-29,-28,-27].every(x=>br.filter(q=>q.x===x).length>=2),br.length)
  b.bag=[Object.assign(new Item(R.itemsByName.spruce_planks.id,9),{slot:36}),Object.assign(new Item(R.itemsByName.oak_planks.id,5),{slot:37})]; h.counted=-1; say('it takes the wood that was asked for, not the bigger heap',h.item('oak_planks')?.name==='oak_planks'&&h.stock('oak_planks')===5&&h.stock('birch_planks')===0)
  put(33,90,33,'oak_planks'); h.placed.add('33,90,33'); const its=shapes.built(h,{x:33,y:90,z:33})&&h.placed.has('33,90,33'); put(33,90,33,'air'); put(33,90,33,'oak_planks'); say('its own block is taken away, and what stands there next is not its own',its&&!h.placed.has('33,90,33'))
  b.players={} }
// ---- a chest, with a game behind it that does what a click does. What broke off in the middle is not done over, only its rest
const chests=async()=>{
  const {Home}=require('../addons/mate/body/home.js'), h=new Home(b,Vec3), at={x:3,y:65,z:-3}, thing=(n,c)=>new Item(R.itemsByName[n].id,c), kind=(x,y)=>x&&y&&x.type===y.type; let win, stop=0
  const into=(x,lo,hi)=>{ for(let i=lo;i<hi&&x.count;i++)if(kind(win.slots[i],x)){const k=Math.min(64-win.slots[i].count,x.count);win.slots[i].count+=k;x.count-=k} for(let i=lo;i<hi;i++)if(x.count&&!win.slots[i]){win.slots[i]=new Item(x.type,x.count);x.count=0} return x.count?x:null }
  const click=({slot:i,mouseButton,mode})=>{ const l=win.slots, c=win.selectedItem
    if(mode===1)l[i]=l[i]&&into(l[i],...(i<27?[27,63]:[0,27]))
    else if(mouseButton){ if(l[i])l[i].count++; else l[i]=new Item(c.type,1); if(!--c.count)win.selectedItem=null }
    else if(kind(l[i],c)){ l[i].count+=c.count; win.selectedItem=null } else { win.selectedItem=l[i]; l[i]=c } }
  b._client.write=(name,m)=>{ if(name==='block_place'){ b.currentWindow=win; setImmediate(()=>b.emit('windowOpen',win)) } if(name==='window_click'){ click(m); if(stop&&!--stop)h.cancel(); setImmediate(()=>b.emit('setWindowItems:7')) } }
  Object.assign(b,{lookAt:async()=>{},swingArm(){},_nextSequence:()=>1,closeWindow(){ if(win.selectedItem)into(win.selectedItem,27,63); win.selectedItem=null; b.currentWindow=null; b.bag=win.slots.slice(27).filter(Boolean) }})
  const open=(chest,bag)=>{ win={id:7,inventoryStart:27,inventoryEnd:63,slots:Array(63).fill(null),selectedItem:null}; chest.forEach((x,i)=>{win.slots[i]=x}); bag.forEach((x,i)=>{win.slots[30+i]=x}); b.bag=bag; h.counted=-1 }
  const go=async a=>{ const c=h.begin({at,...a}); await h.last; return c }, inside=n=>win.slots.slice(0,27).reduce((k,x)=>k+(x&&(!n||x.name===n)?x.count:0),0)
  put(at.x,at.y,at.z,'chest'); b.entity.position=new Vec3(1.5,65,-2.5); h.seen={}; h.place()
  open([],[thing('cobblestone',30)]); const store={do:'store',what:'cobblestone',n:20,had:h.stock('cobblestone')}; stop=9; const one=await go(store), half=inside(), two=await go(store)
  say('a chest: broken off in the middle, the second try puts only the rest in',!one.ok&&half>0&&half<20&&two.ok&&two.got===20&&inside()===20&&h.stock('cobblestone')===10,{half,then:inside(),got:two.got,bag:h.stock('cobblestone')})
  const take={do:'take',what:'cobblestone',n:15,had:h.stock('cobblestone')}; stop=6; await go(take); const mid=inside(), back=await go(take); say('and the same when it takes something out, and what it has not taken yet is back in the chest',mid===8&&back.got===15&&inside()===5&&h.stock('cobblestone')===25,{mid,left:inside(),got:back.got})
  open(Array.from({length:27},()=>thing('dirt',64)),[thing('cobblestone',9)]); const full=await go({do:'store',what:'cobblestone',n:9,had:9}); say('a full chest: none went in, known after one look',full.ok&&full.got===0&&h.stock('cobblestone')===9,[full.ok,full.got,full.why])
  open([thing('iron_ingot',5)],[]); const his=await go({do:'take',what:'iron_ingot',n:64,had:0,his:true}); say('of his the last thing stays in it',his.got===4&&inside('iron_ingot')===1,[his.got,inside()])
}
chests().catch(e=>say('chests: '+e.stack,false)).then(()=>process.exit())
