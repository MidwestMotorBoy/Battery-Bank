from train import run
def p(n,**k): r=run(kc=10.,**k); print(f"{n:52} least gap {r['gap']} can hits kN {r['cans_kN']} finger kN {r['finger_kN']} pushes the cup kN {r['support_kN']} g {r['g']}")
p('as dropped')
p('12x the strip strength',strip=(20.,.12,3000.))
for pit in(22.35,22.65):
    for sl in(.3,.1):
        for d in(3.5,4.5): p(f'pitch {pit} finger depth {d} slack {sl}',pitch=pit,fing=dict(d=d,c=.1,k=12.,slack=sl,ks=15.,y=9e3))
p('pitch 22.65 clear .15 slack .3',pitch=22.65,fing=dict(d=3.5,c=.15,k=12.,slack=.3,ks=15.,y=9e3))
p('pitch 22.95 clear .2 slack .3',pitch=22.95,fing=dict(d=3.5,c=.2,k=12.,slack=.3,ks=15.,y=9e3))
p('no slack, both sides (ideal)',fing=dict(d=3.5,c=.1,k=12.,slack=0.,ks=200.,y=9e3))
