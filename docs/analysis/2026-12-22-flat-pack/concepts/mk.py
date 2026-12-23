s=open('t0.html',encoding='utf-8').read()
i=s.index('<header>'); j=s.index('<script type="importmap">')
body='''<header><h1>Flat pack, second pass</h1>
<p>Four cells in a row, your board lying on the middle two, and a cup and lid around them. Turn the model, and use the slider to pull it apart.</p></header>
<section style="padding-top:0"><div id="view">
<div id="tabs" role="group" aria-label="View"></div>
<div id="stage"><div id="lab"><svg aria-hidden="true"></svg></div><div id="ctl"><span>Apart</span><input id="t" type="range" min="0" max="100" value="0" aria-label="Apart to together"><span>Together</span><button id="cut" aria-pressed="false">Cut open</button></div></div>
<div id="txt"></div></div></section>
<section><h2>How much print error each seal survives</h2><p>I simulated many thousands of random builds. Each one varies the print, the connector's own ring (its drawing allows ±0.3 mm) and the connector's position on the board. A build counts as good only if every side of both port rings stays inside the range that seal can work in.</p>
<table class="stack bars"><thead><tr><th>Port seal</th><th>Print error ±0.15 mm</th><th>±0.25 mm</th><th>±0.35 mm</th></tr></thead><tbody id="mc"></tbody></table>
<p style="margin-top:14px">I had to drop my first flat-pack seal, a thin TPU sheet squeezed under the lid. By hand calculation it needed at least 1,500 N of screw force to seal, which would bend the lid. The two rim lips together need about 55 N, or roughly 11 N per screw.</p></section>
<section id="heat"><h2>Heat, compared with today's box</h2><p>__HEATP__</p>
<table class="stack"><thead><tr><th></th>__HEATH__</tr></thead><tbody id="ht"></tbody></table>
<div class="pics"><figure><img src="__sec_today__" alt="Cross-section of today's box after five minutes at 100 W, coloured by temperature"><figcaption>Today, five minutes into 100 W</figcaption></figure><figure><img src="__sec_flat__" alt="Cross-section of the flat pack after five minutes at 100 W, coloured by temperature"><figcaption>Flat pack with gel, same moment and colours</figcaption></figure></div></section>
<section><h2>What changed since the first flat pack</h2>
<table class="stack"><thead><tr><th></th><th>Today's box</th><th>First flat pack</th><th class="pick">This one</th></tr></thead><tbody id="cmp"></tbody></table></section>
<section><h2>Still open</h2><ol class="q">
<li><b>The lips need a real test.</b>The numbers above are for fit, not for water. The test box in the last tab above is for this. It holds your real board.</li>
<li><b>The seam on the cup's rim.</b>A printed wall has a seam where each layer starts, and it can leak. Put it at a corner, sand it, and grease the lips. Start the two lips at different corners.</li>
<li><b>Drops.</b>The board face passes with little to spare, as noted in the Box view. In a fall onto a narrow side, all four cells push on the lowest one, where today only two are stacked that way. The crush strips are there for this. The screw ears at the corners are new and unchecked. No full drop simulation has been run yet.</li>
<li><b>The pressure vent</b> stays in the design and isn't drawn yet.</li></ol></section>
<footer><p>Concept models, not print files. Checked for clashes against the real board, cells and wire routes, including sliding the core into the cup. Weights are model estimates with 75 g cells. Temperatures come from our thermal model, not from measurements. IP65 means surviving a water jet, not only splashes.</p></footer>
'''
s=s[:i]+body+s[j:]
s=s.replace('<title>Enclosure rework concepts</title>','<title>Flat pack, second pass</title>')
a=s.index('<meta name="claude:search"'); b=s.index('>',a); s=s[:a]+'<meta name="claude:search" content="Interactive 3D page of the second flat-pack enclosure design for a four-cell power bank: printed soft lips for the USB-C port and rim seals, ribs that carry the cells past the board, wire routing, print-error simulation, and heat compared with the current box."'+s[b:]
s=s.replace('</style>','.bars td b{display:block;height:10px;background:var(--hot);margin-top:5px}.pics{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px;margin-top:20px}.pics img{width:100%;display:block;background:#fff}figure{margin:0}figcaption{font-size:14.5px;color:var(--soft);padding-top:6px}@media(max-width:820px){.pics{grid-template-columns:minmax(0,1fr)}}</style>')
a=s.index('const CORE='); b=s.index('// ---- scene')
T='''const CORE=['cells','strips','hold_t','hold_b','gel','gel_mid','beads','bscrew','board'],BOX=['cup','rimlip','lid','lips','guard','gpad','pad','bumpt','bumpb','sides','screw'];
const T={
build:{n:'Cells and board',on:CORE,ex:{board:[34,0,0],bscrew:[50,0,0],gel:[14,0,0]},cam:[[1,-.42,-.95],[21,0,41],88],cam1:[[1,-.42,-.95],[14,0,41],66],loose:1,lab:[['cells',[14,-40,60],'Four cells, 0.5 mm apart'],['hold_b',[14,-40,6],'One holder on each end'],['gel',[23,-12,40],'Gel, onto the two middle cells'],['board',[26.3,-21,45],'Your board, unchanged'],['bscrew',[28,8.6,68],'Four M2 screws']],
 h:`<h3>Weld, screw the board on</h3><ol><li>Push a holder on each end and weld the nickel on from outside.</li><li>Tape a thermistor bead to each outer cell, in the valley on the back.</li><li>Run a bead of gel down the three gaps between the cells.</li><li>Put gel on the middle cells and screw the board down.</li></ol><p>The cells sit closer together than in the first version, which takes back 3 mm of width. That room went into the crush strips on the narrow sides.</p>`},
wires:{n:'Wires',on:CORE,ex:{},cam:[[1,-.22,-.62],[20,0,33],58],fold:1,lab:'wires',
 h:`<h3>Eleven wires, all soldered from the front</h3><p>Drag the slider to fold them.</p><ul><li><b>Bottom edge:</b> PACK−, 1N, CELL2, TS3 and its return, 4P and PACK+.</li><li><b>Bottom corner:</b> TS2 and its return run up the front to J117 and J118.</li><li><b>Top edge:</b> CELL1 and CELL3.</li></ul><p>The thermistor wires now run down the back valleys and under the bottom holder. That leaves the space beside the board free for the ribs.</p><p>TS2 and its return are still the tight ones, about 0.2 mm from F102.</p>`},
seal:{n:'Seals',on:['board','cup','rimlip','lid','lips','guard'],ex:{lid:[0,0,9],lips:[0,0,9],guard:[0,0,17]},cam:[[.42,1,.3],[25,6.5,86],17],cam1:[[.3,1,.22],[27.5,6.5,79.5],9.4],alwayscut:1,cut:0,plane:[[0,-1,0],6.5],lab:[['guard',[21.6,6.5,81.7],'Hard port cover'],['lips',[22.8,6.5,79.1],'Soft lip on the port ring'],['rimlip',[32.6,6.5,78.2],'Two soft lips'],['lid',[33.2,6.5,82.2],'Rigid lid'],['cup',[31,6.5,74],'Cup'],['board',[26.3,6.5,77],'USB-C port']],
 h:`<h3>Two lips, a hard cover, dry screws</h3><p>This is a cut through the middle of one USB port.</p><ul><li><b>Ports:</b> a 0.6 mm soft lip bends over the port's own ring. It works from 0.1 to 0.95 mm of overlap. Today's rigid bore only works from about 0.03 to 0.35 mm.</li><li><b>Port cover:</b> a hard plate sits right on the soft lip. Its holes are 0.35 mm larger than the metal port all round, so a plug hits the plate and not the seal. Two of the lid screws hold it, so you can swap it.</li><li><b>Rim:</b> two lips, one behind the other. If a scratch or a hair opens one, the other still seals.</li><li><b>Screws:</b> all five are outside both lips, in blind holes. A leaking screw can't reach the inside.</li></ul><p>The port sits 0.35 mm behind the cover's face. By my numbers a USB-C plug still seats fully with up to about 0.45 mm. Check this with your own cables on the test box.</p>`},
box:{n:'Box',on:[...CORE,...BOX],box:1,cut:1,plane:[[0,0,-1],45],cutd:[.35,-.25,1],ex:{bumpb:[0,0,-22],pad:[0,0,86],core:[0,0,98],lips:[0,0,120],lid:[0,0,120],guard:[0,0,130],gpad:[0,0,130],screw:[0,0,142],bumpt:[0,0,156]},cam:[[1,-.75,.62],[12,0,112],150],cam1:[[1,-.6,.75],[13,0,42],72],
 lab:[['cup',[31,-18,20],'Cup, with ribs, pad and two rim lips'],['core',[22,-34,40],'Core'],['lid',[8,-40,83],'Lid, with the port lips in it'],['guard',[33,-25,82.3],'Port cover'],['bumpt',[4,-30,88],'Bumper'],['sides',[20,-49,30],'Crush strip']],
 h:`<h3>Slide in, lid on, five screws</h3><p>Press <b>Cut open</b> to see the ribs. One runs down each side of the board and rests on two cells. In a drop onto the board side, the cells push on the ribs and not on your board.</p><p>The ribs reach the strength of nylon near 1,600 g. With solid bumpers, a 1 m drop onto this face is about 2,500 g. So the board face now has two softer honeycomb cushions, which bring my estimate down to about 1,250 to 1,450 g. That is a pass with little to spare, from a simple model.</p><p><b>The screws:</b> the lid screws sit in five ears on the outside of the cup, with nothing left inside for the core to slide past. The cup's back wall dips in between the middle cells, so the fifth screw fits there without adding depth. The ears stick out at the corners, so they still need a drop check.</p><p><b>Five pieces on the H3C:</b> cup, lid, port cover and two holders. The soft parts print into the cup, lid and cover in the same job. <a href="https://www.fabbaloo.com/news/hands-on-with-the-bambu-lab-h3c-3d-printer-part-3">One hands-on review</a> did this with PLA and 75A TPU and reported a good bond. If it doesn't hold for us, the soft parts can print on their own.</p>`},
test:{n:'Test box',on:['k_cup','k_rim','k_carrier','k_board','k_bscrew','k_lid','k_lips','k_guard','k_screw'],cut:1,plane:[[0,-1,0],6.5],cutd:[.4,1,.3],ex:{k_carrier:[0,0,84],k_board:[42,0,84],k_bscrew:[56,0,84],k_lips:[0,0,104],k_lid:[0,0,104],k_guard:[0,0,112],k_screw:[0,0,122]},cam:[[1,-.8,.5],[14,0,90],150],cam1:[[1,-.8,.7],[0,0,40],82],
 lab:[['k_cup',[15,-14,40],'Cup with two rim lips'],['k_carrier',[2,-26,40],'Printed carrier'],['k_board',[11.3,-21,40],'Your real board'],['k_bscrew',[14,-8.6,14.9],'Four M2 screws'],['k_lid',[2,-24,82.5],'Lid with the port lips'],['k_guard',[17,-20,81.5],'Port cover'],['k_screw',[19.1,-31,83.5],'Five M2 × 8 screws']],
 h:`<h3>Print this first</h3><p>It's the real box at full depth, cut down to 69 mm wide. Your real board sits where it will in the flat pack, with no cells. The port openings, soft lips and port cover are the real ones. The two back screws moved in to suit the shorter box.</p><ol><li>Use a spare board, with no power on it.</li><li>Screw it to the carrier and tuck dry tissue behind it.</li><li>Slide it in, then fit the lid, the port cover and the five screws.</li><li>Plug in each of your cables and check that they click in fully.</li><li>Spray it from every side for 3 minutes.</li><li>Dry the outside, open it and look for wet tissue.</li></ol><p>Connector rings vary, so measure them on your boards. Test the board with the smallest rings and the one with the largest.</p>`}};
const MC=[['Today: rigid bore',62,31,13],['First flat pack: solid TPU insert',99.5,93,75],['Now: bending lip under a hard cover',100,99.9,98]];
const HT=__HT__;
const CMP=[['Printed pieces','12','8','5 on the H3C, or 12 if the soft parts print separately'],['Port seal','Rigid bore, 0.32 mm working range','Solid TPU insert, 0.65 mm','Bending lip under a hard cover, 0.85 mm'],['Main seal','Rubber ring in a groove','Flat sheet (needed too much force)','Two bending lips against the smooth lid'],['Lid screws','2, outside the seal','5, inside the seal','5, outside the seal'],['Seals to buy and fit','1 O-ring','None','None'],['Cells in a board-side drop','Stop on posts through the board','Would push on the board','Stop on two cup ribs'],['Board face','2 mm solid bands','2 mm solid bands','Honeycomb cushions, 3.8 to 6.3 mm'],['Narrow sides','2 mm bands at the ends','2 mm bands at the ends','4 mm crush strips, full length'],['Size (mm)','61 × 53 × 96','100 × 38 × 91','101 × 44 × 91'],['Weight, estimated','402 g','403 g','About 418 g, with gel between the cells']];
{const f=(q,r,h,p)=>$(q).innerHTML=r.map(x=>`<tr><th>${x[0]}</th>${x.slice(1).map((c,i)=>`<td data-l="${h[i]}"${i===p?' class="pick"':''}>${c}</td>`).join('')}</tr>`).join('');
f('#mc',MC.map(r=>[r[0],...r.slice(1).map(v=>`${v} % good<b style="width:${v}%"></b>`)]),['±0.15 mm','±0.25 mm','±0.35 mm']);f('#ht',HT.rows,HT.h,HT.pick);f('#cmp',CMP,['Today','First flat pack','This one'],2)}
'''
s=s[:a]+T+s[b:]
def r(a,b,n=1):
    global s; assert s.count(a)==n,(a[:80],s.count(a)); s=s.replace(a,b)
r("for(const k in D.wd)AW['wD:'+k]=D.wd[k];","")
r("const fam=()=>mode==='D'?'wD:':'w:';","const fam=()=>'w:';")
r("let wasCut=false,mode='core',sub='board'","let wasCut=null,mode='build',sub=''")
r("(mode==='D'?DC:CORE).includes(id)","CORE.includes(id)")
r("on=T[mode].v?c.on:[...CORE.filter(x=>!(c.hide||[]).includes(x)),...c.on]","on=c.on")
r("!!(!T[mode].v||c.loose||c.fold||c.box)","!!(c.loose||c.fold||c.box)")
r("setWires(!T[mode].v||c.box?1:","setWires(c.box?1:")
r("const cc=cut&&!!c.cut;","const cc=(cut&&!!c.cut)||!!c.alwayscut;")
r("(T[mode].v&&!c.fold?.86:1)","1")
r("const u=c.up?1:0;","const u=1;")
r("mode==='D'?D.wd:D.w","D.w"); r("(mode==='D'?'D_cells':'cells')","'cells'")
r("go('D');window.__ready","go('build');window.__ready")
r("$('#cut').onclick=()=>{cut=!cut;","$('#cut').onclick=()=>{cut=!cut;")
import json,os
ht=json.load(open('heat.json')) if os.path.exists('heat.json') else dict(p='',h=['a'],rows=[['x','y']],pick=9)
s=s.replace('__HEATP__',ht['p']).replace('__HEATH__',''.join(f'<th{" class=pick" if i==ht["pick"] else ""}>{x}</th>' for i,x in enumerate(ht['h']))).replace('__HT__',json.dumps({k:ht[k] for k in('h','rows','pick')},ensure_ascii=False))
s=s.replace('repeat(5,minmax(0,1fr))','repeat(5,minmax(0,1fr))')
open('template2.html','w',encoding='utf-8').write(s)
