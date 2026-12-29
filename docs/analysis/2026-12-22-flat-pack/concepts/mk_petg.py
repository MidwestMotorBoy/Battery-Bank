# 12-28 evening: PETG holders, soft snap plugs and rings instead of nylon holders with clips. Runs after mk.py and mk_steps.py. DROPS is filled in when the final five runs are done
import re,os
s=open('template2.html',encoding='utf-8').read()
def X(a,b,n=1):
    global s; assert s.count(a)==n,(s.count(a),a[:80]); s=s.replace(a,b)
s=s.replace(",'lips'","").replace(",'k_lips'","").replace(",'s_lips'","").replace("lips:[0,0,104],","").replace("lips:[0,0,17],","").replace("lips:[0,0,62],","").replace("lips:[0,0,120],","").replace("k_lips:[0,0,104],","").replace("k_","k_")
X("'board','pins','shoulder'],BOX","'board','pins','crings','shoulder'],BOX")
X("'hold_t','hold_b','pins'],ex:{hold_t:[0,0,30],pins:[0,0,14],hold_b","'hold_t','hold_b'],ex:{hold_t:[0,0,30],hold_b")
X("['pins',[20.4,22.35,81],'Snap clips, part of the holder'],","")
i=s.index("s2:{b:"); k=s.index("['hold_t',[14,-42,78],'Top holder']",i); s=s[:k]+s[k:].replace("[14,-42,78]","[20,-15,78]",1)      # it no longer reaches the outer cells
i=s.index("<h3>2. Holders on</h3>"); j=s.index("<p>Then push the holders onto the cells.",i)
s=s[:i]+"<h3>2. Holders on</h3><p>The top holder ends beside the two outer cells. They can slide along it when the pack lands on a corner, so they don't tear it.</p><p>Push the holders onto the cells."+s[j+len("<p>Then push the holders onto the cells."):]
X("b:'3. Nickel',on:['cells','ring_t','ring_b','hold_t','hold_b','shoulder','pins','st_t','st_b'],ex:{st_t:[0,0,26],","b:'3. Nickel',on:['cells','ring_t','ring_b','hold_t','hold_b','shoulder','pins','crings','st_t','st_b'],ex:{st_t:[0,0,16],crings:[0,0,28],pins:[0,0,42],")
X("'Two links on top'],","'Two links on top'],['crings',[4,-42,78.4],'Soft ring on each outer cell'],['pins',[20.6,22.75,81],'Soft snap plugs'],")
X("<h3>3. Weld the nickel on</h3>","<h3>3. Weld the nickel on, then the soft rings</h3>")
X("Weld the strips from outside, then cover them with Kapton straight away.","Give each strip a small upward bend between the two cells, so a knock doesn't pull on the welds. Weld the strips from outside, then cover them with Kapton straight away.")
X("Cover it whenever you put it down.</p>`},\ns4","Cover it whenever you put it down.</p><p>Lay a soft ring on each outer cell, with its tab in the shallow pocket of the holder. Push a soft plug through each tab until it clicks into the holder. No glue.</p>`},\ns4")
X("'hold_b','shoulder','pins','st_t','st_b','beads'","'hold_b','shoulder','pins','crings','st_t','st_b','beads'")
X("until both snap clips click","until both soft plugs click")
for k in("'pins','gel','board'],ex","'pins','gel','board','bscrew','pad'","'pins','gel','board','bscrew','dots'"): X(k,k.replace("'pins',","'pins','crings',"))
X("['pins',[20.4,22.35,81],'Two snap clips']","['pins',[20.6,22.75,81],'Two soft plugs']"); X("['pins',[20.4,-22.35,81],'Clips click into the lid']","['pins',[20.6,-22.75,81],'Plugs click into the lid']")
X("The two snap clips already stick out of the same holder.","The two soft plugs already stick out of the same holder.")
X("press until both clips click. A soft collar round each clip centres the lid.","press until both soft plugs click. They also centre the lid.")
X("The port openings, snap clips, rim lips","The port openings, snap plugs, rim lips"); X("Push two snap clips up through the carrier from below and fix each with a drop of superglue at its head. Fit","Press the two soft snap plugs into the carrier from above until they click. Fit")
i=s.index("<p><b>Snap clips tie the lid to the cells and board.</b>"); j=s.index("<p>The rim has two lips, one behind the other",i)
s=s[:i]+"<p><b>Soft plugs tie the lid to the cells and board.</b> They make one module that slides in and out of the cup, and they pull the lid back to centre after a knock. Each is one TPU piece, 6 mm wide, with small beads that click into the holder and the lid. The hard clips I had before broke in the simulated drops once I let PETG crack.</p><p><b>The outer cells may slide.</b> In a drop onto a corner by the ports, the outer cell moves about 3 mm along the one next to it. A holder that ties them together splits, so the top holder now ends beside them. A soft ring between each outer cell and the lid takes its place.</p>"+s[j:]
X("['Clips and collars lining up',","['Plugs and pockets lining up',"); X("'Shoulders and two snap clips on the holder'","'Shoulders and two soft plugs on the holder'")
X("About 432 g with a PETG box and nylon holders, or 417 g all in nylon","About 435 g, all PETG and TPU")
X("The lid's screw holes have 0.45 mm of play, so the lid can stay lined up with the board while the cup sits where it likes.","The lid's screw holes have only 0.2 mm of play, so the lid can't slide far on the cup in a drop. The core has 0.3 mm of room to each side and follows the lid.")
X("Small holes usually print too tight.","Then run a 2.4 mm bit through the five holes in the lid. Small holes usually print too tight.")
D=open('drops_petg.html',encoding='utf-8').read().strip() if os.path.exists('drops_petg.html') else ''
if D: s,n=re.subn(r'<li><b>Drops\.</b>.*?</li>',lambda m:D,s,flags=re.S); assert n==1
for w in('snap clip','nylon','superglue'):
    for m in re.finditer(w,s): print('left:',w,'|',s[max(0,m.start()-60):m.end()+60])
open('template2.html','w',encoding='utf-8').write(s)
