# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes parity.json and shapes/ of this package.

    python3 pkg/geonodes_scene/parity.py     from the root of the repository
"""
import json,os,random
R=random.Random(11); HERE='pkg/geonodes_scene/'; G='GeometryNode'; F='FunctionNode'
TREE='./../geonodes_check/oracle.py:tree'; NODE='./../geonodes_check/oracle.py:node'; T=(1e-6,2e-6); C=[]
r=lambda a,b:round(R.uniform(a,b),4)
floats=lambda n,a=-3,b=3:[r(a,b) for _ in range(n)]
ints=lambda n,a,b:[R.randint(a,b) for _ in range(n)]
def unit(v): l=sum(x*x for x in v)**.5; return [x/l for x in v]
def trs(n,flip=True):
    out=[]
    for _ in range(n):
        w,x,y,z=unit([R.gauss(0,1) for _ in range(4)]); s=[r(.3,2)*(R.choice([1,1,-1]) if flip else 1) for _ in range(3)]
        m=[[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]
        out.append(sum([[round(m[i][j]*s[j],5) for j in range(3)]+[r(-3,3)] for i in range(3)],[])+[0,0,0,1])
    return out
def shape(name,data):
    os.makedirs(HERE+'shapes',exist_ok=True); json.dump(data,open(HERE+'shapes/%s.json'%name,'w')); return './shapes/%s.json'%name
A=lambda t,d,v:{'type':t,'domain':d,'data':v}
def pts(n,**k): return {'points':floats(3*n),'attributes':dict({'radius':A('FLOAT','point',floats(n,.05,.5))},**k)}
def crv(sizes,**k):
    o=[0]
    for s in sizes: o.append(o[-1]+s)
    return {'curves':floats(3*o[-1]),'offsets':o,'attributes':dict({'radius':A('FLOAT','point',floats(o[-1],.05,.5))},**k)}
CUBE='fixture:cube_uv'; SUZ='fixture:suzanne'; GEO=[['Geometry','NodeSocketGeometry']]
PTS=shape('points',pts(14,id=A('INT','point',ints(14,0,99)),group=A('INT','point',ints(14,-3,3)))); FEW=shape('few',pts(3)); CRV=shape('curves',crv([4,5,2,3]))
INS={'instances':[CUBE,FEW,CRV],'handles':[0,1,2,0,1,2,0],'matrices':trs(7)}
PLACED={'instances':[CUBE,FEW],'handles':[1,0,0,1],'matrices':trs(4,False)}
ALL={'join':[SUZ,PTS,CRV,INS]}
def N(name,type,props=None,**inputs): return {'name':name,'type':type,'props':props or {},'inputs':{k.replace('__',' '):v for k,v in inputs.items()}}
def rnd(name,t,seed,**k): return N(name,F+'RandomValue',{'data_type':t},Seed=seed,**k)
def check(name,feature,cases,tol=(0,0),driver=TREE,**k):
    c={'name':name,'driver':driver,'feature':feature if '.' in feature else 'node.'+feature,'tolerance':{'abs':tol[0],'rel':tol[1]}}; c.update(k); c['cases']=cases; C.append(c)
def change(node,geo,nodes=(),links=(),socket='Instances',out=None,props=None,**i):
    """A node that changes the geometry, with the nodes that drive its fields."""
    return {'interface':{'in':GEO,'out':GEO},'nodes':[N('n',G+node,props,**i)]+list(nodes),'links':[['Group Input','Geometry','n',socket],['n',out or socket,'Group Output','Geometry']]+list(links),'inputs':{'Geometry':geo},'props':props or {}}
def table(geo,nodes,outs,domain,n=24,feature_props=None,links=()):
    """Reads fields element by element with Sample Index."""
    K={'FLOAT':'NodeSocketFloat','INT':'NodeSocketInt','BOOLEAN':'NodeSocketBool','FLOAT_VECTOR':'NodeSocketVector','QUATERNION':'NodeSocketRotation','FLOAT4X4':'NodeSocketMatrix'}
    ns=list(nodes); ls=list(links); o=[]
    for i,(a,b,t) in enumerate(outs):
        ns.append(N('s%d'%i,G+'SampleIndex',{'data_type':t,'domain':domain})); o.append(['R%d'%i,K[t]])
        ls+=[['Group Input','Geometry','s%d'%i,'Geometry'],[a,b,'s%d'%i,'Value'],['Group Input','At','s%d'%i,'Index'],['s%d'%i,'Value','Group Output','R%d'%i]]
    return {'interface':{'in':GEO+[['At','NodeSocketInt']],'out':o},'nodes':ns,'links':ls,'inputs':{'Geometry':geo,'At':list(range(n))},'props':feature_props or {}}

sel=rnd('sel','BOOLEAN',3,Probability=.7); loc=rnd('loc','BOOLEAN',5); vec=rnd('vec','FLOAT_VECTOR',7,Min=[-2,-2,-2],Max=[2,2,2]); piv=rnd('piv','FLOAT_VECTOR',8,Min=[-1,-1,-1],Max=[1,1,1]); turn=N('turn',F+'EulerToRotation')
S=[['sel','Value','n','Selection']]; L=[['loc','Value','n','Local Space']]
check('translate instances',G+'TranslateInstances',[change('TranslateInstances',g,[sel,loc,vec],S+L+[['vec','Value','n','Translation']]) for g in (INS,ALL,CUBE)],T)
check('rotate instances',G+'RotateInstances',[change('RotateInstances',g,[sel,loc,vec,piv,turn],S+L+[['vec','Value','turn','Euler'],['turn','Rotation','n','Rotation'],['piv','Value','n','Pivot Point']]) for g in (INS,ALL)],(3e-6,3e-6))
check('scale instances',G+'ScaleInstances',[change('ScaleInstances',g,[sel,loc,vec,piv],S+L+[['vec','Value','n','Scale'],['piv','Value','n','Center']]) for g in (INS,ALL)],(2e-6,2e-6))
mat=N('mat',F+'CombineTransform')
check('set instance transform',G+'SetInstanceTransform',[change('SetInstanceTransform',INS,[sel,vec,piv,mat],S+[['vec','Value','mat','Translation'],['piv','Value','mat','Scale'],['mat','Transform','n','Transform']])],T)
check('geometry to instance',G+'GeometryToInstance',[{'interface':{'in':[['A','NodeSocketGeometry'],['B','NodeSocketGeometry']],'out':GEO},'nodes':[N('n',G+'GeometryToInstance')],'links':[['Group Input',x,'n','Geometry'] for x in 'AB']+[['n','Instances','Group Output','Geometry']],'inputs':{'A':a,'B':b}} for a,b in ((CUBE,PTS),(INS,CRV))],T)
check('instance transform',G+'InstanceTransform',[table(INS,[N('v',G+'InstanceTransform')],[('v','Transform','FLOAT4X4')],'INSTANCE',7)],T)
check('instance rotation',G+'InputInstanceRotation',[table(INS,[N('v',G+'InputInstanceRotation')],[('v','Rotation','QUATERNION')],'INSTANCE',7)],(2e-6,2e-6))
check('instance scale',G+'InputInstanceScale',[table(INS,[N('v',G+'InputInstanceScale')],[('v','Scale','FLOAT_VECTOR')],'INSTANCE',7)],T)
check('instance reference',G+'InputInstanceReference',[table(INS,[N('v',G+'InputInstanceReference')],[('v','Reference Index','INT')],'INSTANCE',7)])
check('instance bounds',G+'InputInstanceBounds',[table(INS,[N('v',G+'InputInstanceBounds',Use__Radius=u)],[('v','Min','FLOAT_VECTOR'),('v','Max','FLOAT_VECTOR')],'INSTANCE',7) for u in (True,False)],T)
rad=rnd('rad','FLOAT',9)
check('instances to points',G+'InstancesToPoints',[change('InstancesToPoints',g,[sel,rad],S+[['rad','Value','n','Radius']],out='Points') for g in (INS,ALL)]+[change('InstancesToPoints',INS,[vec],[['vec','Value','n','Position']],out='Points')],T)
check('points to vertices',G+'PointsToVertices',[change('PointsToVertices',g,[sel],S,socket='Points',out='Mesh') for g in (PTS,ALL)]+[change('PointsToVertices',PTS,socket='Points',out='Mesh')],T)
check('points',G+'Points',[{'interface':{'in':[],'out':GEO},'nodes':[N('n',G+'Points',Count=c),vec,rad],'links':[['n','Points','Group Output','Geometry'],['vec','Value','n','Position'],['rad','Value','n','Radius']]} for c in (9,1,0)]+[{'interface':{'in':[],'out':GEO},'nodes':[N('n',G+'Points',Count=5,Position=[1,2,3])],'links':[['n','Points','Group Output','Geometry']]}],T)
ids=rnd('ids','INT',12,Min=-2,Max=3)
near=lambda geo,d,n,g:table(geo,[N('v',G+'IndexOfNearest')]+([ids] if g else []),[('v','Index','INT'),('v','Has Neighbor','BOOLEAN')],d,n,links=[['ids','Value','v','Group ID']] if g else [])
check('index of nearest',G+'IndexOfNearest',[near(PTS,'POINT',14,False),near(PTS,'POINT',14,True),near(SUZ,'FACE',24,False),near(CRV,'POINT',14,True),near(FEW,'POINT',3,True)])
wide=rnd('ids','INT',13,Min=-900,Max=900)
split=lambda d,g,i,s=True:{'interface':{'in':GEO,'out':GEO},'nodes':[N('n',G+'SplitToInstances',{'domain':d}),i,N('st',G+'StoreNamedAttribute',{'data_type':'INT','domain':'INSTANCE'},Name='of group')]+([sel] if s else []),'links':[['Group Input','Geometry','n','Geometry'],['ids','Value','n','Group ID'],['n','Instances','st','Geometry'],['n','Group ID','st','Value'],['st','Geometry','Group Output','Geometry']]+(S if s else []),'inputs':{'Geometry':g},'props':{'domain':d}}
check('split to instances',G+'SplitToInstances',[split(d,g,i,i is ids) for d,gs in (('POINT',(PTS,CRV,CUBE,ALL)),('EDGE',(CUBE,)),('FACE',(CUBE,SUZ)),('CURVE',(CRV,)),('INSTANCE',(INS,)),('LAYER',(CUBE,))) for g in gs for i in (ids,wide)],T)

def dump(checks):
    parts=[]
    for c in checks:
        cs=c['cases']; head={k:v for k,v in c.items() if k!='cases'}
        parts.append('  {'+json.dumps(head)[1:-1]+', "cases": [\n'+',\n'.join('   '+json.dumps(x,separators=(',',':')) for x in cs)+'\n  ]}')
    return '{\n "port": {"entry": "geonodes_check.main"},\n "checks": [\n'+',\n'.join(parts)+'\n ]\n}\n'
open(HERE+'parity.json','w').write(dump(C))
