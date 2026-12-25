# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes parity.json and shapes/ of this package.

    python3 pkg/geonodes_scene/parity.py     from the root of the repository
"""
import gzip,json,math,os,random,struct,sys,zlib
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
    K={'FLOAT':'NodeSocketFloat','INT':'NodeSocketInt','BOOLEAN':'NodeSocketBool','FLOAT_VECTOR':'NodeSocketVector','FLOAT_COLOR':'NodeSocketColor','QUATERNION':'NodeSocketRotation','FLOAT4X4':'NodeSocketMatrix'}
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

# What is in the scene
OBJ={'cube':{'geometry':CUBE,'props':{'location':[1,2,3],'rotation_euler':[.3,-.5,1.1],'scale':[1,2,.5]}},'Cube 10':{'geometry':FEW,'props':{'location':[-1,0,.5],'scale':[-1,1,1]}},'Cube 9':{'geometry':CRV,'props':{'rotation_euler':[0,0,1]}},
 'low':{'geometry':'fixture:cube','props':{'parent':{'data':'OBJECT','name':'cube'},'location':[0,0,2]}},'eye':{'camera':{'lens':35,'shift_x':.1,'shift_y':-.05,'clip_start':.2,'clip_end':80,'dof.focus_distance':3},'props':{'location':[4,-5,3],'rotation_euler':[1.1,0,.8]}},
 'flat':{'camera':{'type':'ORTHO','ortho_scale':4.5,'sensor_fit':'VERTICAL','sensor_height':20,'shift_y':.2,'dof.focus_object':{'data':'OBJECT','name':'cube'}},'props':{'location':[0,-6,1],'rotation_euler':[1.4,0,0]}},'tall':{'camera':{'sensor_fit':'HORIZONTAL','sensor_width':30}}}
COL={'inner':{'objects':['low'],'props':{'instance_offset':[.5,0,0]}},'Inner 2':{'objects':['Cube 9','low']},'outer':{'objects':['cube','Cube 10','Cube 9'],'children':['Inner 2','inner'],'props':{'instance_offset':[0,1,0]}}}
def scene(**k): return dict({'objects':OBJ,'collections':COL},**k)
D=lambda t,n:{'data':t,'name':n}
K={'Transform':'NodeSocketMatrix','Location':'NodeSocketVector','Rotation':'NodeSocketRotation','Scale':'NodeSocketVector','Geometry':'NodeSocketGeometry'}
def info(name,space,inst=False,**k): return dict({'scene':scene(),'interface':{'in':[],'out':[[a,b] for a,b in K.items()]},'nodes':[{'name':'n','type':G+'ObjectInfo','props':{'transform_space':space},'inputs':{'Object':D('OBJECT',name),'As Instance':inst}}],'links':[['n',a,'Group Output',a] for a in K],'props':{'transform_space':space}},**k)
check('object info',G+'ObjectInfo',[info(n,s,i) for n in ('cube','Cube 10','Cube 9','low') for s in ('ORIGINAL','RELATIVE') for i in (False,True)],(3e-6,3e-6))
def col(name,space,apart,reset): return {'scene':scene(),'interface':{'in':[],'out':GEO},'nodes':[{'name':'n','type':G+'CollectionInfo','props':{'transform_space':space},'inputs':{'Collection':D('COLLECTION',name),'Separate Children':apart,'Reset Children':reset}}],'links':[['n','Instances','Group Output','Geometry']],'props':{'transform_space':space}}
check('collection info',G+'CollectionInfo',[col('outer',s,a,z) for s in ('ORIGINAL','RELATIVE') for a,z in ((False,False),(True,False),(True,True))],(2e-6,2e-6))
def first(ns,ls,o,k,n):  # The location of object k of a list
    return ns+[N('g'+n,G+'ListGetItem',{'socket_type':'OBJECT'},Index=k),N('i'+n,G+'ObjectInfo')],ls+[o+['g'+n,'List'],['g'+n,'Value','i'+n,'Object'],['i'+n,'Location','Group Output','L'+n]]
def kids(name,deep,count):
    ns=[{'name':'n','type':G+'CollectionChildren','props':{},'inputs':{'Collection':D('COLLECTION',name),'Recursive':deep}},N('a',G+'ListLength',{'data_type':'OBJECT'}),N('b',G+'ListLength',{'data_type':'COLLECTION'})]; ls=[['n','Objects','a','List'],['n','Collections','b','List'],['a','Length','Group Output','A'],['b','Length','Group Output','B']]
    for k in range(count): ns,ls=first(ns,ls,['n','Objects'],k,str(k))
    ns+=[N('c',G+'ListGetItem',{'socket_type':'COLLECTION'},Index=0),N('d',G+'CollectionInfo')]; ls+=[['n','Collections','c','List'],['c','Value','d','Collection'],['d','Instances','Group Output','Geometry']]
    return {'scene':scene(),'interface':{'in':[],'out':GEO+[['A','NodeSocketInt'],['B','NodeSocketInt']]+[['L%d'%k,'NodeSocketVector'] for k in range(count)]},'nodes':ns,'links':ls}
check('collection children',G+'CollectionChildren',[kids('outer',False,3),kids('outer',True,4)],T)
CAM={'Projection Matrix':'NodeSocketMatrix','Focal Length':'NodeSocketFloat','Sensor':'NodeSocketVector','Shift':'NodeSocketVector','Clip Start':'NodeSocketFloat','Clip End':'NodeSocketFloat','Focus Distance':'NodeSocketFloat','Is Orthographic':'NodeSocketBool','Orthographic Scale':'NodeSocketFloat'}
# Render settings stay from one case to the next, so each says all of them.
RENDER={'resolution_x':1920,'resolution_y':1080,'resolution_percentage':100,'pixel_aspect_x':1.0,'pixel_aspect_y':1.0}
def cam(name,**r): return {'scene':scene(props={'render.'+k:v for k,v in dict(RENDER,**r).items()}),'interface':{'in':[],'out':[[a,b] for a,b in CAM.items()]},'nodes':[{'name':'n','type':G+'CameraInfo','props':{},'inputs':{'Camera':D('OBJECT',name)}}],'links':[['n',a,'Group Output',a] for a in CAM]}
check('camera info',G+'CameraInfo',[cam(n,**k) for n in ('eye','flat','tall') for k in ({},{'resolution_x':600,'resolution_y':900,'resolution_percentage':50},{'pixel_aspect_x':2.0,'pixel_aspect_y':1.0})],(2e-6,3e-6))
# Bone Info
RIG={'bones':[{'name':'hip','head':[.1,0,.2],'tail':[.3,.4,1.1],'roll':.4,'props':{'envelope_distance':.6,'head_radius':.15,'tail_radius':.35},'pose':{'location':[.2,-.1,.3],'rotation_quaternion':[.8,.36,-.48,0.0],'scale':[1.2,.9,.7]}},
    {'name':'spine','parent':'hip','connected':True,'head':[.3,.4,1.1],'tail':[.2,.9,1.9],'roll':-1.1,'pose':{'location':[.5,.5,.5],'rotation_mode':'XYZ','rotation_euler':[.3,-.6,.9]}},
    {'name':'arm','parent':'spine','head':[.7,.2,1.5],'tail':[1.9,.1,1.4],'props':{'inherit_scale':'ALIGNED','use_local_location':False},'pose':{'location':[-.2,.1,.4],'rotation_mode':'AXIS_ANGLE','rotation_axis_angle':[1.1,.6,0.0,.8],'scale':[1.0,1.5,1.0]}},
    {'name':'loose','head':[-1,0,0],'tail':[-1,0,-2]}],'props':{'location':[1,-2,.5],'rotation_euler':[.2,.7,-.4],'scale':[1.5,1,.8]}}
BONE={**{k:'NodeSocketMatrix' for k in ('Pose','Local Pose','Transform Pose','Rest Pose')},'Rest Length':'NodeSocketFloat','Exists':'NodeSocketBool','Envelope Distance':'NodeSocketFloat','Radius Head':'NodeSocketFloat','Radius Tail':'NodeSocketFloat'}
def bone(name,space='ORIGINAL',rig=RIG,ob='rig',leave=()): return {'scene':scene(objects=dict(OBJ,rig=rig)),'interface':{'in':[],'out':[[a,b] for a,b in BONE.items() if a not in leave]},'nodes':[{'name':'n','type':G+'BoneInfo','props':{'transform_space':space},'inputs':{'Armature':D('OBJECT',ob),'Bone Name':name}}],'links':[['n',a,'Group Output',a] for a in BONE if a not in leave],'props':{'transform_space':space}}
check('bone info',G+'BoneInfo',[bone(n,s) for n in ('hip','spine','arm','loose') for s in ('ORIGINAL','RELATIVE')]+[bone('arm',rig=dict(RIG,data={'pose_position':'REST'})),bone('none'),dict(bone('none',leave=('Exists',)),errors=True),bone(''),dict(bone('hip',ob='cube'),errors=True)],(2e-6,3e-6))
# Sample Sound Frequencies
def wav(name,rate,channels,bits,seconds,real=False):  # Two tones that rise, and a click in the middle.
    n=int(rate*seconds); out=b''
    for i in range(n):
        for c in range(channels):
            t=i/rate; x=.45*math.sin(2*math.pi*(300+200*c+400*t)*t)+.3*math.sin(2*math.pi*(1700-500*c)*t)*t/seconds+(.2 if i==n//2 else 0)
            if real: out+=struct.pack('<f',x)
            elif bits==8: out+=bytes([128+round(x*120)])
            else: out+=round(x*(1<<(bits-1))*.95).to_bytes(bits//8,'little',signed=True)
    b=channels*bits//8; fmt=struct.pack('<HHIIHH',3 if real else 1,channels,rate,rate*b,b,bits)
    body=b'WAVEfmt '+struct.pack('<I',16)+fmt+b'data'+struct.pack('<I',len(out))+out
    open(HERE+'files/'+name,'wb').write(b'RIFF'+struct.pack('<I',len(body))+body); return './files/'+name
SOUNDS={'both':{'file':wav('both.wav',8000,2,16,.7)},'mono':{'file':'./files/both.wav','props':{'use_mono':True}},'byte':{'file':wav('byte.wav',11025,1,8,.3)},'deep':{'file':wav('deep.wav',4000,2,24,.3)},'real':{'file':wav('real.wav',4000,1,32,.2,True)},'bass':{'file':wav('bass.wav',4000,3,16,.2),'props':{'use_mono':True}},'round':{'file':wav('round.wav',4000,6,16,.1),'props':{'use_mono':True}}}
SIN=[['Time','NodeSocketFloat'],['Mix','NodeSocketBool'],['Channel','NodeSocketInt'],['Low','NodeSocketFloat'],['High','NodeSocketFloat']]
TIMES=[-.2,0,.01,.1,.123,.21,.3,.35,.42,.5,.69,.8,5]
def heard(name,size='1024',window='Hann',mix=True,channel=0,low=200.0,high=900.0,times=TIMES):
    each=lambda v: v if isinstance(v,list) else [v]*len(times)
    ls=[['Group Input',a,'n',b] for a,b in (('Time','Time'),('Mix','All Channels'),('Channel','Channel'),('Low','Low'),('High','High'))]+[['n','Amplitude','Group Output','A']]
    return {'scene':{'sounds':{name:SOUNDS[name]}},'interface':{'in':SIN,'out':[['A','NodeSocketFloat']]},'nodes':[{'name':'n','type':G+'SampleSoundFrequencies','props':{},'inputs':{'Sound':D('SOUND',name),'FFT Size':size,'Window Function':window}}],'links':ls,
        'inputs':{'FFT Size':size,'Window Function':window,'Time':times,'Mix':each(mix),'Channel':each(channel),'Low':each(low),'High':each(high)}}
check('sample sound',G+'SampleSoundFrequencies',[heard('both',s) for s in ('128','256','512','1024','2048','4096','8192','16384','32768')]+[heard('both',window=w) for w in ('Hamming','Blackman','Rectangular')]+[heard('both',mix=[i%3==0 for i in range(13)],channel=[i%4-1 for i in range(13)],low=[i*90.0 for i in range(13)],high=[2500-i*170.0 for i in range(13)]),heard('both',mix=False,channel=1),heard('mono',mix=False),heard('mono',mix=False,channel=1),heard('both',low=0.0,high=1e6),heard('byte'),heard('deep',mix=False,channel=1),heard('real','256'),heard('bass','256'),heard('round','128')],(1e-6,3e-6))
LINES=shape('strokes',{'layers':[{'name':'A','strokes':floats(9),'offsets':[0,3],'attributes':{}},{'name':'B','strokes':floats(12),'offsets':[0,2,4],'attributes':{}}],'attributes':{}})
# XPBD Solver. A world is a bundle with geometries and effectors, and the attributes of a geometry say what each effector does to it.
def turns(n): return sum([unit([R.gauss(0,1) for _ in range(4)]) for _ in range(n)],[])
def solved(geos,effects={},ask=(),solver={},stored={},steps=1,**k):
    """geos: a geometry by its path. effects: a type and its items by path. stored: attributes that nodes put on a geometry, by path."""
    ns=[]; ls=[]; at=None; vals={}; ins=[]; outs=[]
    def put(path,kind,src):
        nonlocal at
        n='at%d'%len(ns); ns.append(N(n,'NodeStoreBundleItem',{'socket_type':kind},Path=path)); ls.append(src+[n,'Item'])
        if at: ls.append(at+[n,'Bundle'])
        at=[n,'Bundle']
    def given(geo):  # A pair is a geometry with instances, and the seed of their ids.
        i='In%d'%len(ins); ins.append([i,'NodeSocketGeometry'])
        if not isinstance(geo,tuple): vals[i]=geo; return ['Group Input',i]
        vals[i]=geo[0]; ns.extend([N(i+'id',G+'SetID'),rnd(i+'v','INT',geo[1],Min=0,Max=4)]); ls.extend([['Group Input',i,i+'id','Geometry'],[i+'v','Value',i+'id','ID']]); return [i+'id','Geometry']
    for path,geo in geos.items():
        o=given(geo)
        for i,(name,d,t,v) in enumerate(stored.get(path,())):
            q='st%d'%len(ns); ns.append(N(q,G+'StoreNamedAttribute',{'data_type':t,'domain':d},Name=name)); ls.append(o+[q,'Geometry']); o=[q,'Geometry']
            if isinstance(v,dict): ns.append(dict(v,name=q+'v')); ls.append([q+'v','Value',q,'Value'])
            else: ns[-1]['inputs']['Value']=v
        put(path,'GEOMETRY',o)
    for path,(kind,items) in effects.items():
        items=dict({'Type':('STRING',kind)},**items); n='ef%d'%len(ns)
        ns.append({'name':n,'type':'NodeCombineBundle','props':{'bundle_items':[{'name':a,'socket_type':'BUNDLE' if t=='PREVIOUS' else t} for a,(t,_) in items.items()]},'inputs':{a:v for a,(t,v) in items.items() if t not in ('GEOMETRY','PREVIOUS')}})
        for a,(t,v) in items.items():
            if t=='GEOMETRY': ls.append(given(v)+[n,a])
            if t=='PREVIOUS': ns.append(N(n+'was','NodeCombineBundle',{'bundle_items':[{'name':'geometry','socket_type':'GEOMETRY'}]})); ls+=[given(v)+[n+'was','geometry'],[n+'was','Bundle',n,a]]
        put(path,'BUNDLE',[n,'Bundle'])
    for i in range(steps):
        ns.append({'name':'n%d'%i,'type':G+'XPBDSolver','props':{},'inputs':dict({'Delta Time':.05,'Solver Path':'solver'},**solver)}); ls.append(at+['n%d'%i,'World']); at=['n%d'%i,'World']
    for i,(path,t) in enumerate([(p,'GEOMETRY') for p in list(geos)+list(ask)]+[('solver/residual_error','FLOAT')]):
        ns.append(N('g%d'%i,'NodeGetBundleItem',{'socket_type':t},Path=path)); outs.append(['O%d'%i,{'GEOMETRY':'NodeSocketGeometry','FLOAT':'NodeSocketFloat'}[t]]); ls+=[at+['g%d'%i,'Bundle'],['g%d'%i,'Item','Group Output','O%d'%i]]
    return dict({'interface':{'in':ins,'out':outs},'nodes':ns,'links':ls,'inputs':vals},**k)
def loose(n,turn=True,**k):
    a={'velocity':A('FLOAT_VECTOR','point',floats(3*n)),'external_force':A('FLOAT_VECTOR','point',floats(3*n,-9,9)),'mass':A('FLOAT','point',[0 if i==2 else r(.2,3) for i in range(n)])}
    if turn: a.update({'rotation':A('QUATERNION','point',turns(n)),'angular_velocity':A('FLOAT_VECTOR','point',floats(3*n)),'external_torque':A('FLOAT_VECTOR','point',floats(3*n)),'moment_of_inertia':A('FLOAT_VECTOR','point',[0]*3+floats(3*n-3,.2,2))})
    return dict(a,**k)
P=lambda path,name:'sim:prop:%s:%s'%(path,name)
Q=lambda path,name:'sim:prop_prev:%s:%s'%(path,name)
def ribs(sizes,attrs,step=.3):  # Curves whose points are about as far apart as hair.
    o=[0]; p=[]
    for s in sizes:
        at=floats(3,-1,1)
        for _ in range(s): p+=[round(x,4) for x in at]; at=[x+y for x,y in zip(at,[step*z for z in unit([R.gauss(.6,.5) for _ in range(3)])])]
        o.append(o[-1]+s)
    return {'curves':p,'offsets':o,'attributes':attrs(o[-1])}
FREE=shape('xpbd_free',{'points':floats(42),'attributes':loose(14)}); PLAIN=shape('xpbd_plain',{'points':floats(42),'attributes':loose(14,False)})
HELD=shape('xpbd_held',{'points':floats(42),'attributes':loose(14,**{P('pin','selection'):A('BOOLEAN','point',[i%2==0 for i in range(14)]),P('pin','position'):A('FLOAT_VECTOR','point',floats(42)),P('pin','compliance'):A('FLOAT','point',[0 if i%4 else r(0,.01) for i in range(14)]),
    Q('pin','selection'):A('BOOLEAN','point',[i%3==0 for i in range(14)]),Q('pin','position'):A('FLOAT_VECTOR','point',floats(42)),P('in/turn','selection'):A('BOOLEAN','point',[i%3!=0 for i in range(14)]),P('in/turn','rotation'):A('QUATERNION','point',turns(14)),P('in/turn','compliance'):A('FLOAT','point',floats(14,0,.01)),
    Q('in/turn','selection'):A('BOOLEAN','point',[i%2==0 for i in range(14)]),Q('in/turn','rotation'):A('QUATERNION','point',turns(14)),P('slow','linear'):A('FLOAT','point',floats(14,0,30)),P('slow','angular'):A('FLOAT','point',floats(14,0,9))})})
PIN={'pin':('Blender.Constraint.PinPosition',{'lambda_attribute':('STRING','pull'),'error_threshold':('FLOAT',.01)})}; TURN={'in/turn':('Blender.Constraint.PinRotation',{})}; SLOW={'slow':('Blender.Damping',{})}
XT=(2e-5,2e-5); X=G+'XPBDSolver'
check('xpbd free points',X,[solved({'a':g},solver=s) for g in (FREE,PLAIN,CRV,INS) for s in ({'Substeps':4},{'Substeps':3,'Delta Time':.1})]+[solved({'a':FREE},solver={'Delta Time':0.0}),solved({'a':FREE,'b/c':PLAIN},solver={'Substeps':1},steps=3)],XT)
check('xpbd damping and pins',X,[solved({'a':HELD},e,solver=s) for e in (SLOW,PIN,TURN,dict(PIN,**TURN,**SLOW)) for s in ({'Substeps':4},{'Substeps':5,'Constraint Iterations':3,'Begin':.2,'End':.7})],XT)
WEIGHT=('external_force','POINT','FLOAT_VECTOR',[0,0,-9.8])
some=lambda seed,a,b,t='FLOAT':rnd('',t,seed,**({'Probability':a} if t=='BOOLEAN' else {'Min':a,'Max':b}))
LINKS={'cloth/edge':('Blender.Constraint.EdgeLength',{'error_threshold':('FLOAT',.002)})}; ACROSS={'cloth/across':('Blender.Constraint.CrossEdgeLength',{})}
SHEET=[WEIGHT,('mass','POINT','FLOAT',some(31,.5,2)),(P('cloth/edge','rest_length'),'EDGE','FLOAT',some(32,.05,.9)),(P('cloth/edge','compliance'),'EDGE','FLOAT',some(33,0,.001)),(P('cloth/across','rest_position'),'POINT','FLOAT_VECTOR',some(34,[-1,-1,-1],[1,1,1],'FLOAT_VECTOR')),(P('cloth/across','compliance'),'EDGE','FLOAT',some(35,0,.001)),
    (P('pin','selection'),'POINT','BOOLEAN',some(36,.3,0,'BOOLEAN')),(P('pin','position'),'POINT','FLOAT_VECTOR',some(37,[-1,-1,-1],[1,1,1],'FLOAT_VECTOR'))]
check('xpbd cloth',X,[solved({'a':g},e,solver=s,stored={'a':SHEET}) for g in (CUBE,SUZ,'fixture:cylinder','fixture:uv_sphere') for e,s in ((LINKS,{'Substeps':4,'Constraint Iterations':2}),(dict(LINKS,**ACROSS,**PIN),{'Substeps':3}))],XT)
def rods(n): return loose(n,**{'moment_of_inertia':A('FLOAT_VECTOR','point',[.02]*3*n),'mass':A('FLOAT','point',[r(.5,2) for i in range(n)]),P('hair/stretch','rest_length'):A('FLOAT','point',floats(n,.2,.4)),P('hair/stretch','compliance'):A('FLOAT','point',floats(n,0,.001)),P('hair/bend','rest_bend_rotation'):A('QUATERNION','point',turns(n)),P('hair/bend','compliance'):A('FLOAT','point',floats(n,0,.01)),
    P('pin','selection'):A('BOOLEAN','point',[i%5==0 for i in range(n)]),P('pin','position'):A('FLOAT_VECTOR','point',floats(3*n,-1,1)),P('in/turn','selection'):A('BOOLEAN','point',[i%5==0 for i in range(n)]),P('in/turn','rotation'):A('QUATERNION','point',turns(n))})
HAIR=shape('xpbd_hair',ribs([5,1,2,7],rods))
STRETCH={'hair/stretch':('Blender.Constraint.RodStretchShear',{'lambda_position_attribute':('STRING','pull p'),'lambda_rotation_attribute':('STRING','pull r')})}; BEND={'hair/bend':('Blender.Constraint.RodBendTwist',{'error_threshold':('FLOAT',.05)})}
check('xpbd rods',X,[solved({'a':HAIR},e,solver=s) for e in (STRETCH,BEND,dict(STRETCH,**BEND,**PIN,**TURN)) for s in ({'Substeps':4,'Delta Time':.02},{'Substeps':3,'Constraint Iterations':3,'Delta Time':.02})],(1e-4,2e-5))  # A spin is the difference of two rotations times 400.
def grains(n,span=1.3): return {'points':floats(3*n,-span,span),'attributes':{'velocity':A('FLOAT_VECTOR','point',floats(3*n)),'external_force':A('FLOAT_VECTOR','point',[0,0,-9]*n),'radius':A('FLOAT','point',floats(n,0,.2)),'static_friction':A('FLOAT','point',floats(n,0,1)),'dynamic_friction':A('FLOAT','point',floats(n,0,1))}}
GRAINS=shape('xpbd_grains',grains(300)); SEEDS=shape('xpbd_seeds',grains(40)) # A point that is nearly on a surface gets its direction out of rounding, so where meshes are turned there are fewer.
HAIRS=shape('xpbd_hairs',ribs([6,4,8],lambda n:grains(n)['attributes'],.4))
MOVED=({'instances':[CUBE,SUZ],'handles':[0,1,0],'matrices':trs(3,False),'attributes':{'id':A('INT','instance',[4,9,2])}}); OLD=({'instances':[SUZ,CUBE],'handles':[1,0,1],'matrices':trs(3,False),'attributes':{'id':A('INT','instance',[2,9,7])}})
def wall(geo,was=None,**k):
    e=wall_(geo,**k)
    if was: e['wall'][1]['previous']=('PREVIOUS',was)
    return e
def wall_(geo,**k): return {'wall':('Blender.Collider.Mesh',dict({'geometry':('GEOMETRY',geo),'margin':('FLOAT',.05),'friction':('FLOAT',.6)},**k)),'touch':('Blender.CollisionContacts',{})}
TOUCH=['touch/plane_contacts','touch/edge_contacts']; ON=('BOOLEAN',True)
check('xpbd collisions',X,[solved({'a':g},wall(w,**k),TOUCH,solver=s) for g,w,k,s in ((GRAINS,CUBE,{},{'Substeps':1}),(GRAINS,CUBE,{'compliance':('FLOAT',.0005)},{'Substeps':4,'Constraint Iterations':2}),(GRAINS,CUBE,{'is_boundary':ON},{'Substeps':3}),(GRAINS,SUZ,{},{'Substeps':2,'Delta Time':.02}),(SEEDS,MOVED,{},{'Substeps':3}),(HAIRS,SUZ,{'use_edge_contacts':ON},{'Substeps':2,'Delta Time':.02}),
    (HAIRS,CUBE,{'use_edge_contacts':ON},{'Substeps':1}),(HAIRS,CUBE,{'use_edge_contacts':ON},{'Substeps':4,'Constraint Iterations':2}),(HAIRS,CUBE,{'use_edge_contacts':ON,'is_boundary':ON},{'Substeps':2}))],XT)
ball=json.load(open('tools/parity/fixtures/uv_sphere.json')); ROUND=shape('xpbd_round',dict(ball,positions=[round(x*(.7 if i%3 else 1.4)+.2*(i%3==2),5) for i,x in enumerate(ball['positions'])]))
check('xpbd moving colliders',X,[solved({'a':g},wall(new,was=old,**k),TOUCH,solver=s) for g,new,old,k,s in ((SEEDS,MOVED,OLD,{},{'Substeps':3,'Begin':.1,'End':.6}),(SEEDS,(MOVED,1),(OLD,2),{'deforming':ON},{'Substeps':2}),(SEEDS,(INS,3),(INS,4),{},{'Substeps':2}),(GRAINS,'fixture:uv_sphere',ROUND,{'deforming':ON},{'Substeps':4}),(HAIRS,'fixture:uv_sphere',ROUND,{'deforming':ON,'use_edge_contacts':ON},{'Substeps':3}),(GRAINS,CUBE,SUZ,{'deforming':ON},{'Substeps':2}))],(1e-4,2e-5))  # A velocity is the difference of two places times 60, and a turning matrix is good to 1e-6.
MATRIX=[N('to',F+'CombineTransform',Translation=[.3,-.2,.5],Rotation=[.4,.2,-.9],Scale=[1.5,1.5,1.5])]
TAGS=[N('split',F+'SplitString',String='soft,wet',Separator=','),N('tags','NodeStoreBundleItem',{'socket_type':'STRING','structure_type':'LIST'},Path='tags'),N('tagged',G+'SetGeometryBundle')]
def tagged(c,filter):  # Puts tags on the first geometry, between its input and what takes it.
    at=next(l for l in c['links'] if l[:2]==['Group Input','In0']); to=at[2:]
    c['links'].remove(at); c['links']+=[at[:2]+['tagged','Geometry'],['split','List','tags','Item'],['tags','Bundle','tagged','Bundle'],['tagged','Geometry']+to]; c['nodes']+=TAGS
    for n in c['nodes']:
        if n['type']==X: n['inputs']['Filter']=filter
    return c
def placed(c): c['nodes']+=MATRIX; c['links'].append(['to','Transform','n0','Simulation to World']); return c
check('xpbd filters and spaces',X,[placed(solved({'a':SEEDS},wall(CUBE),TOUCH,solver={'Substeps':3}))]+[tagged(solved({'a':GRAINS,'b':FREE},wall(CUBE,filter=('STRING',f)),TOUCH,solver={'Substeps':2}),g) for f,g in (('dry, wet',''),('dry',''),('wet','soft'),('','dry'))]
    +[solved({'a':g},e,solver={'Substeps':2},errors=True) for g,e in ((PLAIN,dict(PIN,**LINKS)),(CUBE,dict(LINKS,**ACROSS)),(CRV,dict(STRETCH,**BEND)),(LINES,SLOW))],XT)
def place(node,settings,out,**k): return dict({'scene':scene(**k),'interface':{'in':[],'out':[['L','NodeSocketVector']]},'nodes':[N('n',G+node,settings),N('i',G+'ObjectInfo')],'links':[['n',out,'i','Object'],['i','Location','Group Output','L']]})
check('active camera',G+'InputActiveCamera',[place('InputActiveCamera',{},'Active Camera',props={'camera':D('OBJECT',n)}) for n in ('eye','flat')],T)
check('object',G+'InputObject',[place('InputObject',{'object':D('OBJECT',n)},'Object') for n in ('cube','low')],T)
check('self object',G+'SelfObject',[dict(c,interface={'in':[],'out':[['L','NodeSocketVector'],['S','NodeSocketVector']]},links=c['links']+[['i','Scale','Group Output','S']]) for c in [place('SelfObject',{},'Self Object')]])
check('collection',G+'InputCollection',[{'scene':scene(),'interface':{'in':[],'out':GEO},'nodes':[N('n',G+'InputCollection',{'collection':D('COLLECTION',n)}),N('i',G+'CollectionInfo',Separate__Children=True)],'links':[['n','Collection','i','Collection'],['i','Instances','Group Output','Geometry']]} for n in ('outer','inner')],T)
# Realize Instances
DEEP={'instances':[INS,CUBE],'handles':[0,1,0],'matrices':trs(3)}
iv=rnd('iv','FLOAT',21); ii_=rnd('ii','INT',22); dep=rnd('dep','INT',23,Min=-1,Max=2); rall=rnd('rall','BOOLEAN',24)
def real(geo,props=None,ids=False,extra=(),links=(),**i):
    ns=[N('n',G+'RealizeInstances',props,**i),N('a',G+'StoreNamedAttribute',{'data_type':'FLOAT','domain':'INSTANCE'},Name='shade'),iv]+list(extra); ls=[['Group Input','Geometry','a','Geometry'],['iv','Value','a','Value'],['n','Geometry','Group Output','Geometry']]+list(links)
    if ids: ns+=[N('si',G+'SetID'),ii_]; ls+=[['a','Geometry','si','Geometry'],['ii','Value','si','ID'],['si','Geometry','n','Geometry']]
    else: ls.append(['a','Geometry','n','Geometry'])
    return {'interface':{'in':GEO,'out':GEO},'nodes':ns,'links':ls,'inputs':{'Geometry':geo},'props':props or {}}
varied=([sel,dep,rall],S+[['dep','Value','n','Depth'],['rall','Value','n','Realize All']])
check('realize instances',G+'RealizeInstances',[real(g,ids=i,Preserve__Normals=k) for g in (INS,DEEP,ALL) for i,k in ((False,False),(True,True))]+[real(DEEP,None,False,*varied),real(DEEP,None,True,*varied),real(DEEP,None,False,Realize__All=False,Depth=1),real(CUBE),real({'instances':[CUBE],'handles':[0],'matrices':trs(1)}),real({'instances':[LINES,CRV],'handles':[0,1,0],'matrices':trs(3)}),real(INS,{'realize_to_point_domain':True})],(2e-6,2e-6))
def seen(name,apart): return {'scene':scene(),'interface':{'in':[],'out':GEO},'nodes':[{'name':'c','type':G+'CollectionInfo','props':{},'inputs':{'Collection':D('COLLECTION',name),'Separate Children':apart}},N('n',G+'RealizeInstances')],'links':[['c','Instances','n','Geometry'],['n','Geometry','Group Output','Geometry']]}
check('realize collections',G+'RealizeInstances',[seen(n,a) for n in ('outer','inner') for a in (False,True)],(3e-6,3e-6))
# Grease Pencils
def strokes(name,sizes):
    o=[0]
    for z in sizes: o.append(o[-1]+z)
    n,c=o[-1],len(sizes)
    return {'name':name,'strokes':floats(3*n),'offsets':o,'attributes':{'vertex_color':A('FLOAT_COLOR','point',floats(4*n,0,1)),'fill_color':A('FLOAT_COLOR','curve',floats(4*c,0,1)),'opacity':A('FLOAT','point',floats(n,0,1)),'fill_opacity':A('FLOAT','curve',floats(c,0,1)),'softness':A('FLOAT','curve',floats(c,0,1)),
      'init_time':A('FLOAT','curve',floats(c,0,50)),'delta_time':A('FLOAT','point',floats(n,0,5)),'fill_id':A('INT','curve',ints(c,0,4)),'hide_stroke':A('BOOLEAN','curve',[bool(x) for x in ints(c,0,1)])}}
PENCIL=shape('pencil',{'layers':[strokes('Ink',[3,4,2]),strokes('Fill',[5,3]),strokes('Notes',[2,2,3])],'attributes':{'weight':A('FLOAT','layer',[.5,2,-1]),'kind':A('INT','layer',[4,7,9])}})
def drawn(node,outs,domain): return {'interface':{'in':GEO,'out':GEO},'nodes':[N('v',G+node)]+[N('st%d'%i,G+'StoreNamedAttribute',{'data_type':t,'domain':domain},Name='seen %d'%i) for i,(o,t) in enumerate(outs)],
  'links':[['Group Input','Geometry','st0','Geometry']]+[['v',o,'st%d'%i,'Value'] for i,(o,t) in enumerate(outs)]+[['st%d'%i,'Geometry','st%d'%(i+1),'Geometry'] for i in range(len(outs)-1)]+[['st%d'%(len(outs)-1),'Geometry','Group Output','Geometry']],'inputs':{'Geometry':PENCIL}}
for n,node,outs in (('color','Color',[('Point','FLOAT_COLOR'),('Fill','FLOAT_COLOR')]),('draw time','DrawTime',[('Creation Time','FLOAT'),('Delta Time','FLOAT')]),('fill id','FillID',[('Fill ID','INT')]),('opacity','Opacity',[('Point','FLOAT'),('Fill','FLOAT')]),('stroke softness','StrokeSoftness',[('Softness','FLOAT')]),('stroke visibility','StrokeVisibility',[('Is Hidden','BOOLEAN')])):
    check('grease pencil '+n,G+'GreasePencil'+node,[drawn('GreasePencil'+node,outs,d) for d in ('POINT','CURVE')],T)
hue=N('hue',F+'CombineColor')
pen=lambda node,g,ns=(),ls=(),**i:dict(change(node,g,[sel]+list(ns),S+list(ls),socket='Grease Pencil',**i))
check('set grease pencil color',G+'SetGreasePencilColor',[dict(pen('SetGreasePencilColor',g,[vec,iv],[['vec','Value','n','Color'],['iv','Value','n','Opacity']],Mode=m),inputs={'Geometry':g,'Mode':m}) for m in ('Stroke','Fill','Both') for g in (PENCIL,LINES)],T)
def depth(order,after=(),links=(),out=None): return {'interface':{'in':GEO,'out':GEO},'nodes':[{'name':'n','type':G+'SetGreasePencilDepth','props':{},'inputs':{'Depth Order':order}}]+list(after),'links':[['Group Input','Geometry','n','Grease Pencil']]+(list(links) or [['n','Grease Pencil','Group Output','Geometry']]),'inputs':{'Geometry':PENCIL,'Depth Order':order}}
JOIN=N('j',G+'JoinGeometry'); END=['j','Geometry','Group Output','Geometry']; OWN=['Group Input','Geometry','j','Geometry']; SET=['n','Grease Pencil','j','Geometry']
check('set grease pencil depth',G+'SetGreasePencilDepth',[depth(o) for o in ('2D Layers','3D Location')]+[depth('3D Location',[JOIN],l+[END]) for l in ([OWN,SET],[SET,OWN])]+[depth('3D Location',[N('m',G+'MergeLayers')],[['n','Grease Pencil','m','Grease Pencil'],['m','Grease Pencil','Group Output','Geometry']])]
    +[depth('3D Location',[N('i',G+'GeometryToInstance'),N('m',G+'RealizeInstances')],[['n','Grease Pencil','i','Geometry'],['i','Instances','m','Geometry'],['m','Geometry','Group Output','Geometry']])],T)
check('set grease pencil softness',G+'SetGreasePencilSoftness',[pen('SetGreasePencilSoftness',g,[iv],[['iv','Value','n','Softness']]) for g in (PENCIL,LINES,CUBE)],T)
check('grease pencil to curves',G+'GreasePencilToCurves',[dict(change('GreasePencilToCurves',PENCIL,[sel] if s else [],S if s else [],socket='Grease Pencil',out='Curves',Layers__as__Instances=a)) for a in (True,False) for s in (False,True)]+[change('GreasePencilToCurves',CUBE,socket='Grease Pencil',out='Curves')],T)
AGAIN=shape('again',{'layers':[strokes('A',[3,2]),strokes('B',[2]),strokes('C',[4,2]),strokes('D',[3])],'attributes':{'weight':A('FLOAT','layer',[.5,2,-1,4]),'kind':A('INT','layer',[4,7,9,1])}})
same=N('same',F+'IntegerMath',{'operation':'MODULO'},Value_001=2); ix=N('ix',G+'InputIndex')
check('merge layers',G+'MergeLayers',[dict(change('MergeLayers',g,([sel] if s else [])+[same,ix],(S if s else [])+[['ix','Index','same','Value'],['same','Value','n','Group ID']],socket='Grease Pencil',Mode=m),inputs={'Geometry':g,'Mode':m}) for m in ('By Name','By Group ID') for g in (AGAIN,PENCIL) for s in (False,True)],T)
# Files
def from_file(node,path,out,**i): return {'interface':{'in':[],'out':GEO},'nodes':[N('n',G+node,Path=path,**i)],'links':[['n',out,'Group Output','Geometry']]}
FM='./../formats/testdata/'
check('import text',G+'ImportText',[{'interface':{'in':[],'out':[['H','NodeSocketInt'],['L','NodeSocketInt']]},'nodes':[N('n',G+'ImportText',Path=p),N('h',F+'HashValue',{'data_type':'STRING'}),N('l',F+'StringLength')],'links':[['n','String','h','Value'],['n','String','l','String'],['h','Hash','Group Output','H'],['l','Length','Group Output','L']]} for p in ('./files/note.txt','./files/table.csv')])
check('import csv',G+'ImportCSV',[from_file('ImportCSV','./files/table.csv','Point Cloud'),from_file('ImportCSV','./files/semi.csv','Point Cloud',Delimiter=';'),from_file('ImportCSV','./files/semi.csv','Point Cloud')],T)
check('import ply',G+'ImportPLY',[from_file('ImportPLY',FM+'ply/'+f,'Mesh') for f in ('text.ply','bent.ply','in/words.ply','in/points.ply','in/strips.ply','both.ply','uvs.ply','in/big.ply','in/splat.ply')],T)
check('import stl',G+'ImportSTL',[from_file('ImportSTL',FM+'stl/'+f,'Mesh') for f in ('text.stl','in/odd.stl','plain.stl')],T)
check('import obj',G+'ImportOBJ',[from_file('ImportOBJ',FM+'obj/'+f,'Instances') for f in ('plain.obj','full.obj','splines.obj','bits.obj','triangles.obj','in/colors.obj','in/curves.obj','in/names.obj','in/points.obj','in/materials.obj')],T)
# Images, and Gaussian splats in SPZ.
W=random.Random(5)
def binary(name,data): open(HERE+'files/'+name,'wb').write(data); return './files/'+name
def png(name,w,h,bits,channels):
    chunk=lambda t,d: struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d))
    rows=b''.join(b'\0'+W.randbytes(w*channels*bits//8) for _ in range(h))
    return binary(name,b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,bits,{1:0,3:2,4:6}[channels],0,0,0))+chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b''))
def tga(name,w,h): return binary(name,struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,w,h,32,8)+W.randbytes(w*h*4))
def tiff(name,w,h):
    tags=[(256,3,w),(257,3,h),(258,3,8),(259,3,1),(262,3,1),(273,4,8+2+12*9+4),(277,3,1),(278,3,h),(279,4,w*h)]
    return binary(name,struct.pack('<2sHIH',b'II',42,8,len(tags))+b''.join(struct.pack('<HHII',t,k,1,v) for t,k,v in tags)+bytes(4)+W.randbytes(w*h))
def spz(name,version,degree,n=6,fraction=12):
    sh=(degree+1)**2-1; parts=[W.randbytes(n*k) for k in (9,1,3,3,3 if version==2 else 4,sh*3)]; head=lambda streams:struct.pack('<4sIIBBBB',b'NGSP',version,n,degree,fraction,0,streams)
    if version<4: return binary(name,gzip.compress(head(0)+b''.join(parts),mtime=0))
    raw=[b'\x28\xb5\x2f\xfd\xa0'+struct.pack('<I',len(p))+struct.pack('<I',1|len(p)<<3)[:3]+p for p in parts]
    return binary(name,head(6)+struct.pack('<I12x',32)+b''.join(struct.pack('<QQ',len(z),len(p)) for z,p in zip(raw,parts))+b''.join(raw))
SPLATS=[spz('v2.spz',2,1),spz('v3.spz',3,3),spz('v3_none.spz',3,0),spz('v4.spz',4,4),spz('v4_two.spz',4,2)]
check('import spz',G+'ImportSPZ',[from_file('ImportSPZ',f,'Points') for f in SPLATS],T)
IMAGES={'rgba':{'file':png('rgba.png',7,5,8,4)},'deep':{'file':png('deep.png',5,4,16,4)},'rgb':{'file':png('rgb.png',6,6,8,3)},'grey':{'file':png('grey.png',4,3,8,1)},'targa':{'file':tga('straight.tga',5,3)},'tiff':{'file':tiff('grey.tif',6,4)},'photo':{'file':'./files/small.jpg'},'light':{'file':'./../pixels/fixtures/hdr/narrow.hdr'},
    'plain':{'props':{'generated_width':3,'generated_height':2,'generated_color':[.2,.5,.9,.6]}},'grid':{'props':{'generated_type':'UV_GRID','generated_width':80,'generated_height':70}},'floats':{'props':{'use_generated_float':True,'generated_type':'UV_GRID','generated_width':70,'generated_height':40}},
    'packed':{'file':'./files/rgba.png','props':{'alpha_mode':'CHANNEL_PACKED'}},'opaque':{'file':'./files/rgba.png','props':{'alpha_mode':'NONE'}},'multiplied':{'file':'./files/rgba.png','props':{'alpha_mode':'PREMUL'}}}
def with_image(name,case): case['scene']={'images':{name:IMAGES[name]}}; return case
IMG=lambda n:{'data':'IMAGE','name':n}
OUT=[['Width','NodeSocketInt'],['Height','NodeSocketInt'],['Has Alpha','NodeSocketBool'],['Frame Count','NodeSocketInt'],['FPS','NodeSocketFloat']]
info=lambda n,nodes,links:with_image(n,{'interface':{'in':[],'out':OUT},'nodes':nodes,'links':links+[['n',o,'Group Output',o] for o,_ in OUT],'inputs':{}})
check('image info',G+'ImageInfo',[info(n,[N('n',G+'ImageInfo',Image=IMG(n))],[]) for n in IMAGES])
check('image',G+'InputImage',[info(n,[N('i',G+'InputImage',{'image':IMG(n)}),N('n',G+'ImageInfo')],[['i','Image','n','Image']]) for n in ('rgba','light')])
SPOTS=shape('spots',{'points':floats(180,-1.6,1.6),'attributes':{}})
def lookup(n,how='Linear',past='REPEAT'):
    p={'interpolation':how,'extension':past}
    return with_image(n,table(SPOTS,[N('n',G+'ImageTexture',p,Image=IMG(n))],[('n','Color','FLOAT_COLOR'),('n','Alpha','FLOAT')],'POINT',60,p))
check('image texture',G+'ImageTexture',[lookup('rgba',h,p) for h in ('Linear','Closest','Cubic') for p in ('REPEAT','EXTEND','CLIP','MIRROR')]+[lookup(n) for n in IMAGES if n not in ('rgba','deep')],(1e-6,4e-6))
# OpenColorIO converts 16-bit files, with a power function that is only good to about 1e-5.
check('image texture, 16 bits',G+'ImageTexture',[lookup('deep')],(1e-6,3e-5))
some=rnd('ids','INT',9,Min=0,Max=6)
check('merge points',G+'MergePoints',[change('MergePoints',g,[some],[['ids','Value','n','Merge ID']],'Geometry') for g in (PTS,CUBE,SUZ,ALL)]+[change('MergePoints',g,[some,sel],S+[['ids','Value','n','Merge ID']],'Geometry') for g in (PTS,CUBE,ALL)]+[change('MergePoints',ALL,socket='Geometry')],T)
typed=lambda g,t:(lambda c:(c['inputs'].update(Type=t),c)[1])(change('PointsSetType',g,socket='Points',Type=t))
check('set point cloud type',G+'PointsSetType',[typed(g,t) for g in (PTS,ALL) for t in ('3D Gaussian Splat','Points')],T)
splat=change('PointsSetType',PTS,socket='Points',Type='3D Gaussian Splat',nodes=[N('m',G+'MergeByDistance',Distance=1.5)]); splat['links']=[['Group Input','Geometry','n','Points'],['n','Points','m','Geometry'],['m','Geometry','Group Output','Geometry']]; splat['inputs']['Type']='3D Gaussian Splat'
check('merge keeps the type',G+'PointsSetType',[splat],T)
# Node tools. What a node says is stored in an attribute, because a tool only leaves geometry.
TOOL='./../geonodes_check/oracle.py:tool'
def chain(nodes,links,stores,first='Group Input'):
    """Stores outputs one after the other, as (node, output, type, domain)."""
    ns=list(nodes); ls=list(links); last=(first,'Geometry')
    for i,(a,o,t,d) in enumerate(stores):
        ns.append(N('w%d'%i,G+'StoreNamedAttribute',{'data_type':t,'domain':d},Name='got%d'%i)); ls+=[[last[0],last[1],'w%d'%i,'Geometry'],[a,o,'w%d'%i,'Value']]; last=('w%d'%i,'Geometry')
    return ns,ls+[[last[0],last[1],'Group Output','Geometry']]
def tooled(geo,nodes,links,stores,tool=None,first='Group Input',**k):
    ns,ls=chain(nodes,links,stores,first); return dict({'interface':{'in':GEO,'out':GEO},'nodes':ns,'links':ls,'geometry':geo,'tool':tool or {'mode':'OBJECT'},'inputs':{},'props':{}},**k)
def marked(verts):
    """The cube with these vertices selected, and the edges and faces between them, as edit mode keeps them."""
    m=json.load(open('tools/parity/fixtures/cube_uv.json')); e=m['edges']; f=m['face_offsets']; c=m['corner_verts']
    sets=(('.select_vert','point',[[i] for i in range(8)]),('.select_edge','edge',[e[i:i+2] for i in range(0,len(e),2)]),('.select_poly','face',[c[x:y] for x,y in zip(f,f[1:])]))
    return {'mesh':CUBE,'attributes':{n:A('BOOLEAN',d,[all(v in verts for v in x) for x in xs]) for n,d,xs in sets}}
MARKED=marked([0,1,2,3,5]); NONE=marked([]); EVERY=marked(range(8))
PLACE={'location':[1,-2,.5],'rotation_euler':[.3,.7,-1.1],'scale':[2,2,2]}
quat=unit([.4,-.2,.7,.3])
check('3d cursor',G+'Tool3DCursor',[tooled(CUBE,[N('n',G+'Tool3DCursor')],[],[('n','Location','FLOAT_VECTOR','POINT'),('n','Rotation','QUATERNION','POINT')],dict(mode=m,cursor_position=[1,2,3],cursor_rotation=quat),object=o) for m,o in (('OBJECT',{}),('OBJECT',PLACE),('EDIT',PLACE))],(2e-6,2e-6),TOOL)
check('mouse position',G+'ToolMousePosition',[tooled(CUBE,[N('n',G+'ToolMousePosition')],[],[('n',o,'INT','POINT') for o in ('Mouse X','Mouse Y','Region Width','Region Height')],dict(mode='OBJECT',mouse_position=[120,45],region_size=[800,600]))],(0,0),TOOL)
check('viewport transform',G+'ViewportTransform',[tooled(CUBE,[N('n',G+'ViewportTransform')],[],[('n','Projection','FLOAT4X4','POINT'),('n','View','FLOAT4X4','POINT'),('n','Is Orthographic','BOOLEAN','POINT')],dict(mode='OBJECT',viewport_projection_matrix=floats(16),viewport_view_matrix=floats(16),viewport_is_perspective=p),object=PLACE) for p in (True,False)],(4e-6,4e-6),TOOL)
check('active element',G+'ToolActiveElement',[tooled(NONE,[N('n',G+'ToolActiveElement',{'domain':d})],[],[('n','Index','INT','POINT'),('n','Exists','BOOLEAN','POINT')],{'mode':m},active=a,props={'domain':d}) for d in ('POINT','EDGE','FACE','LAYER') for m,a in (('EDIT',{'VERT':3}),('EDIT',{'EDGE':5}),('EDIT',{'FACE':2}),('EDIT',{}),('OBJECT',{}))],(0,0),TOOL)
SOFT={'mesh':CUBE,'attributes':{'.sculpt_mask':A('FLOAT','point',[0,.25,.5,1,1,.75,0,.1])}}
PICKED=dict(json.load(open(HERE+PTS[2:]))); PICKED['attributes']=dict(PICKED['attributes'],**{'.selection':A('BOOLEAN','point',[i%3==0 for i in range(14)])})
STRANDS=dict(json.load(open(HERE+CRV[2:]))); STRANDS['attributes']=dict(STRANDS['attributes'],**{'.selection':A('FLOAT','point',[round(i%5/4,2) for i in range(14)])})
seen=lambda ds:[('s',o,t,d) for d in ds for o,t in (('Selection','BOOLEAN'),('Float','FLOAT'))]
MESHY=('POINT','EDGE','FACE'); LINEAR=('POINT','CURVE')
check('selection',G+'ToolSelection',[tooled(g,[N('s',G+'ToolSelection')],[],seen(d),{'mode':m}) for g,d,m in ((MARKED,MESHY,'EDIT'),(MARKED,MESHY,'OBJECT'),(SOFT,MESHY,'SCULPT'),(CUBE,MESHY,'SCULPT'),(EVERY,MESHY,'EDIT'),(PICKED,('POINT',),'EDIT'),(STRANDS,LINEAR,'EDIT'),(STRANDS,LINEAR,'SCULPT_CURVES'),(STRANDS,LINEAR,'OBJECT'))],T,TOOL)
def chosen(g,seeing,mode,domain,type):
    p={'domain':domain,'selection_type':type}; by=rnd('by','BOOLEAN' if type=='BOOLEAN' else 'FLOAT',4,**({'Probability':.6} if type=='BOOLEAN' else {'Min':-.5,'Max':1.5}))
    return tooled(g,[N('n',G+'ToolSetSelection',p),by,N('s',G+'ToolSelection')],[['Group Input','Geometry','n','Geometry'],['by','Value','n','Selection']],seen(seeing),{'mode':mode},'n',props=p)
check('set selection',G+'ToolSetSelection',[chosen(g,s,m,d,t) for t in ('BOOLEAN','FLOAT') for g,s,m,ds in ((EVERY,MESHY,'EDIT',MESHY),(MARKED,MESHY,'EDIT',MESHY),(CUBE,MESHY,'SCULPT',MESHY),(CUBE,MESHY,'OBJECT',('POINT',)),(PICKED,('POINT',),'EDIT',('POINT',)),(STRANDS,LINEAR,'EDIT',LINEAR)) for d in ds],T,TOOL)
def gizmo(kind,props,value,**i): return {'interface':{'in':GEO,'out':GEO},'nodes':[N('n',G+kind,props,**i),N('j',G+'JoinGeometry')]+value,'links':[['n','Transform','j','Geometry'],['Group Input','Geometry','j','Geometry'],['j','Geometry','Group Output','Geometry']]+([['v','Value','n','Value']] if value else []),'inputs':{'Geometry':CUBE},'props':props}
GV=[N('v','ShaderNodeMath')]
check('dial gizmo',G+'GizmoDial',[gizmo('GizmoDial',{'color_id':c},GV) for c in ('PRIMARY','SECONDARY','X','Y','Z')])
check('linear gizmo',G+'GizmoLinear',[gizmo('GizmoLinear',{'color_id':c,'draw_style':d},GV) for c,d in (('PRIMARY','ARROW'),('SECONDARY','CROSS'),('X','BOX'),('Y','ARROW'),('Z','ARROW'))])
flags=['use_%s_%s'%(a,b) for a in ('translation','rotation','scale') for b in 'xyz']
check('transform gizmo',G+'GizmoTransform',[gizmo('GizmoTransform',{},[]),gizmo('GizmoTransform',{f:False for f in flags},[])])
# The normals of this file point almost exactly against those of its faces. There the direction of the stored turn is noise, and Blender itself is off by 5e-4.
turned=from_file('ImportPLY',FM+'ply/cut.ply','Mesh'); turned['nodes']+=[N('nn',G+'InputNormal'),N('st',G+'StoreNamedAttribute',{'data_type':'FLOAT_VECTOR','domain':'CORNER'},Name='normal')]
turned['links']=[['n','Mesh','st','Geometry'],['nn','Normal','st','Value'],['st','Geometry','Group Output','Geometry']]; turned['attributes']=['normal','sharp_edge','Left side','Right']
check('normals of a ply',G+'ImportPLY',[turned],(1e-3,0))

# Operators.
OPER='./../geonodes_check/oracle.py:operator'
def cloud(n,select=None):
    p=pts(n,id=A('INT','point',ints(n,0,99)),tint=A('FLOAT_COLOR','point',floats(4*n,0,1)),on=A('BOOLEAN','point',[R.random()<.5 for _ in range(n)]),far=A('FLOAT_VECTOR','point',floats(3*n)),flat=A('FLOAT2','point',floats(2*n)))
    if select is not None: p['attributes']['.selection']=select
    return p
half=lambda n:A('BOOLEAN','point',[i%3!=1 for i in range(n)]); none=lambda n:A('BOOLEAN','point',[False]*n); soft=lambda n:A('FLOAT','point',[round(i%4/3,3) for i in range(n)])
NAMES=['radius','id','tint','on','far','flat','.selection']
def points_op(first,second=None,props=None,**k):
    o={'a':{'geometry':first,'props':{'location':[1,2,3]}}}
    if second: o['b']={'geometry':second,'props':{'location':[-1,0,0]}}
    return dict({'scene':{'objects':o},'active':'a','selected':sorted(o),'mode':'EDIT','props':props or {},'attributes':NAMES},**k)
CL=[shape('cloud_%d'%i,c) for i,c in enumerate((cloud(12),cloud(12,half(12)),cloud(9,none(9)),cloud(9,soft(9)),cloud(7,A('BOOLEAN','point',[True]*7))))]
check('select all points','op.pointcloud.select_all',[points_op(a,b,{'action':t}) for t in ('TOGGLE','SELECT','DESELECT','INVERT') for a,b in ((CL[0],None),(CL[1],CL[2]),(CL[2],None),(CL[3],CL[4]))],driver=OPER)
check('select random points','op.pointcloud.select_random',[points_op(a,b,{'seed':q,'probability':p}) for a,b,q,p in ((CL[0],None,0,.5),(CL[1],CL[2],7,.3),(CL[3],None,-5,.8),(CL[2],None,3,1),(CL[4],None,3,0))],driver=OPER)
check('delete points','op.pointcloud.delete',[points_op(a,b) for a,b in ((CL[0],None),(CL[1],CL[2]),(CL[3],None),(CL[2],CL[4]))],driver=OPER)
check('duplicate points','op.pointcloud.duplicate',[points_op(a,b) for a,b in ((CL[0],None),(CL[1],CL[2]),(CL[3],None),(CL[2],CL[4]))],driver=OPER)
check('separate points','op.pointcloud.separate',[points_op(a,b) for a,b in ((CL[0],None),(CL[1],CL[2]),(CL[3],CL[4]))],driver=OPER)
VAL={'value_float':.7,'value_float_vector_2d':[.1,-.2],'value_float_vector_3d':[1,2,-3],'value_int':42,'value_color':[.1,.4,.9,.5],'value_bool':True}
check('set point attribute','op.pointcloud.attribute_set',[points_op(a,b,{t:VAL[t]},active_attribute={'a':n}) for n,t in (('radius','value_float'),('id','value_int'),('tint','value_color'),('on','value_bool'),('far','value_float_vector_3d'),('flat','value_float_vector_2d'),('position','value_float_vector_3d')) for a,b in ((CL[1],CL[3]),(CL[0],None))]+[points_op(CL[1],None,{},active_attribute={'a':'radius'})],driver=OPER)
check('add random points','op.object.pointcloud_random_add',[{'scene':{},'props':p} for p in ({},{'location':[1,2,3],'rotation':[.1,.2,.3]})],driver=OPER)
# A group with an input of each kind, on objects that are set up differently.
KINDS=[['Geometry','NodeSocketGeometry'],['Offset','NodeSocketVector'],['Pick','NodeSocketBool'],['Size','NodeSocketFloat'],['Count','NodeSocketInt']]
def modified(stacks,props=None):
    return {'interface':{'in':KINDS,'out':GEO},'nodes':[N('p',G+'SetPosition'),N('r',G+'StoreNamedAttribute',{'data_type':'FLOAT','domain':'POINT'},Name='size'),N('q',G+'StoreNamedAttribute',{'data_type':'INT','domain':'POINT'},Name='count')],
        'links':[['Group Input','Geometry','p','Geometry'],['Group Input','Offset','p','Offset'],['Group Input','Pick','p','Selection'],['p','Geometry','r','Geometry'],['Group Input','Size','r','Value'],['r','Geometry','q','Geometry'],['Group Input','Count','q','Value'],['q','Geometry','Group Output','Geometry']],
        'scene':{'objects':{n:{'geometry':CL[0]} for n in stacks}},'modifiers':stacks,'active':sorted(stacks)[0],'selected':sorted(stacks),'props':props or {},'attributes':NAMES+['size','count']}
SET={'Offset':[1,.5,-.25],'Pick':True,'Size':.25,'Count':3}
FROM={'Offset':{'attribute':'far'},'Pick':{'attribute':'on'},'Size':{'attribute':'radius'},'Count':5}
stack=lambda v:[{'name':'m','values':v}]
check('copy node group','op.object.geometry_node_tree_copy_assign',[modified({'a':stack(SET)}),modified({'a':stack(FROM),'b':stack(SET)})],T,OPER)
check('toggle attribute input','op.object.geometry_nodes_input_attribute_toggle',[modified({'a':stack(v)},{'modifier_name':'m','input_name':{'input':n}}) for v,n in ((SET,'Size'),(FROM,'Size'),(FROM,'Offset'),({},'Pick'),(FROM,'Count'))],T,OPER)
check('move to nodes','op.object.geometry_nodes_move_to_nodes',[modified({'a':stack(v),'b':stack(SET)},{'use_selected_objects':u}) for v in (SET,FROM,{}) for u in (False,True)],T,OPER)
# The object itself: its data, where it is, and node trees on it.
still=lambda c:dict(c,mode='OBJECT')
check('point cloud objects','object.POINTCLOUD',[still(points_op(CL[0],CL[1])),still(points_op(CL[3]))]+[modified({'a':stack(v)}) for v in (SET,FROM,{})],T,OPER)
# Bakes. The tree of the first group moves points with the time and keeps a field, a number and a text beside them.
BAKED='./../geonodes_check/oracle.py:baked'
SIZES=[['Geometry','NodeSocketGeometry'],['Size','NodeSocketFloat']]
KEPT=[{'name':'Geometry','socket_type':'GEOMETRY'},{'name':'Far','socket_type':'FLOAT','attribute_domain':'POINT'},{'name':'Many','socket_type':'INT'},{'name':'Turn','socket_type':'ROTATION'},{'name':'Said','socket_type':'STRING'}]
def with_bake(geo,**k):
    ns=[N('t',G+'InputSceneTime'),N('c','ShaderNodeCombineXYZ'),N('p',G+'SetPosition'),N('m','ShaderNodeMath',{'operation':'MULTIPLY'}),N('i',G+'InputPosition'),N('d','ShaderNodeVectorMath',{'operation':'LENGTH'}),N('e',F+'EulerToRotation'),N('v',F+'ValueToString',{'data_type':'FLOAT'},Decimals=2),
        N('b',G+'Bake',{'bake_items':KEPT}),N('w',G+'StoreNamedAttribute',{'data_type':'FLOAT','domain':'POINT'},Name='far'),N('x',G+'StoreNamedAttribute',{'data_type':'INT','domain':'POINT'},Name='many'),N('y',G+'StoreNamedAttribute',{'data_type':'QUATERNION','domain':'POINT'},Name='turn'),N('l',F+'StringLength'),N('z',G+'StoreNamedAttribute',{'data_type':'INT','domain':'POINT'},Name='letters')]
    ls=[['t','Frame','m','Value'],['Group Input','Size','m','Value_001'],['m','Value','c','X'],['c','Vector','p','Offset'],['Group Input','Geometry','p','Geometry'],['i','Position','d','Vector'],['c','Vector','e','Euler'],['m','Value','v','Value'],
        ['p','Geometry','b','Geometry'],['d','Value','b','Far'],['t','Frame','b','Many'],['e','Rotation','b','Turn'],['v','String','b','Said'],
        ['b','Geometry','w','Geometry'],['b','Far','w','Value'],['w','Geometry','x','Geometry'],['b','Many','x','Value'],['x','Geometry','y','Geometry'],['b','Turn','y','Value'],['b','Said','l','String'],['y','Geometry','z','Geometry'],['l','Length','z','Value'],['z','Geometry','Group Output','Geometry']]
    return dict({'interface':{'in':SIZES,'out':GEO},'nodes':ns,'links':ls,'geometry':geo,'values':{'Size':.5},'read':[1,2,3]},**k)
STATE=[{'name':'Geometry','socket_type':'GEOMETRY'},{'name':'Steps','socket_type':'INT'},{'name':'Old','socket_type':'VECTOR','attribute_domain':'POINT'}]
def with_steps(geo,**k):
    ns=[N('o',G+'SimulationOutput',{'state_items':STATE}),N('i',G+'SimulationInput',{'paired_output':'o'}),N('c','ShaderNodeCombineXYZ'),N('p',G+'SetPosition'),N('a',F+'IntegerMath',{'operation':'ADD'},Value_001=1),N('q',G+'InputPosition'),N('k','ShaderNodeVectorMath',{'operation':'SCALE'}),
        N('w',G+'StoreNamedAttribute',{'data_type':'FLOAT_VECTOR','domain':'POINT'},Name='old'),N('x',G+'StoreNamedAttribute',{'data_type':'INT','domain':'POINT'},Name='steps')]
    ls=[['Group Input','Geometry','i','Geometry'],['i','Geometry','p','Geometry'],['Group Input','Size','c','Z'],['i','Delta Time','c','X'],['c','Vector','p','Offset'],['p','Geometry','o','Geometry'],['i','Steps','a','Value'],['a','Value','o','Steps'],['q','Position','o','Old'],
        ['o','Geometry','w','Geometry'],['o','Old','w','Value'],['w','Geometry','x','Geometry'],['o','Steps','x','Value'],['x','Geometry','Group Output','Geometry']]
    return dict({'interface':{'in':SIZES,'out':GEO},'nodes':ns,'links':ls,'geometry':geo,'values':{'Size':.5},'read':[1,2,3,4]},**k)
LONG={'bake_mode':'ANIMATION'}; PLAY=[['frame',i] for i in (1,2,3,4)]
one_bake='op.object.geometry_node_bake_'; make=['object.geometry_node_bake_single',{'node':'b'}]; later=[['value','Size',-2.0]]
FT=(2e-6,2e-6)
check('bake one node',one_bake+'single',[with_bake(g,node='b',bakes={'b':b},before=s,after=later,read=[1,2,3,5]) for g,b,s in ((CUBE,LONG,[]),(PTS,LONG,[]),(CUBE,{},[['frame',3]]),(CUBE,dict(LONG,use_custom_simulation_frame_range=True,frame_start=2,frame_end=3),[]))]
    +[with_steps(CUBE,node='o',after=later),with_steps(PTS,node='o',before=PLAY,after=later,read=[1,2.5,3,7]),with_bake(CUBE,node='b',saved=True,modifier={'bake_target':'DISK'},bakes={'b':LONG},after=later),with_bake(CUBE,node='b',saved=True,bakes={'b':dict(LONG,bake_target='DISK',use_custom_path=True,directory='@/here')},after=later)],FT,BAKED)
check('delete a bake',one_bake+'delete_single',[with_bake(CUBE,node='b',bakes={'b':LONG},before=[make]+later),with_steps(CUBE,node='o',before=[['object.geometry_node_bake_single',{'node':'o'}]]+later),with_bake(CUBE,node='b',saved=True,modifier={'bake_target':'DISK'},bakes={'b':LONG},before=[make]+later)],FT,BAKED)
check('pack a bake',one_bake+'pack_single',[with_bake(CUBE,node='b',saved=True,modifier={'bake_target':'DISK'},bakes={'b':LONG},before=[make]+later)],FT,BAKED)
check('unpack a bake',one_bake+'unpack_single',[with_bake(CUBE,node='b',saved=True,modifier=dict({'bake_directory':'@/bakes'} if o else {}),bakes={'b':LONG},before=[make]+later,props={'method':m}) for m in ('USE_LOCAL','WRITE_LOCAL','USE_ORIGINAL','WRITE_ORIGINAL') for o in (0,1)],FT,BAKED)
check('bake simulations','op.object.simulation_nodes_cache_bake',[with_steps(g,props={'selected':s},before=b,after=later) for g,s,b in ((CUBE,False,[]),(PTS,True,PLAY),(CRV,False,[]))],FT,BAKED)
check('delete simulations','op.object.simulation_nodes_cache_delete',[with_steps(CUBE,props={'selected':s},before=b+later) for s,b in ((False,PLAY),(True,[['object.simulation_nodes_cache_bake',{}]]))]+[with_steps(CUBE,props={'selected':False},after=PLAY+later,read=[4,5,1,2]),with_steps(CUBE,props={'selected':False},after=[['frame',1],['frame',2],['frame',5]],read=[5,3,1,2,4])],FT,BAKED)
# A bake that Blender wrote, with one of everything: files/bake is what `python3 pkg/geonodes_scene/parity.py bake` says to run.
EACH=[{'name':'Geometry','socket_type':'GEOMETRY'},{'name':'Field','socket_type':'FLOAT','attribute_domain':'POINT'},{'name':'Vector','socket_type':'VECTOR'},{'name':'Color','socket_type':'RGBA'},{'name':'Yes','socket_type':'BOOLEAN'},{'name':'Matrix','socket_type':'MATRIX'},{'name':'Text','socket_type':'STRING'},{'name':'Bundle','socket_type':'BUNDLE'}]
WEIGHTY={'mesh':CUBE,'attributes':{'warm':A('FLOAT','point',floats(8)),'side':A('INT','face',ints(6,0,9)),'on':A('BOOLEAN','edge',[i%2==0 for i in range(12)]),'paint':A('FLOAT_COLOR','corner',floats(96,0,1))},'materials':['red','blue']}
def with_each(**k):
    said='A text of more than a hundred letters goes to the file with the numbers, so this one is that long, and then some.'
    ns=[N('t',G+'InputSceneTime'),N('s',G+'GeometryToInstance'),N('u',G+'TranslateInstances'),N('q',G+'Points',Count=4),N('j',G+'JoinGeometry'),N('c','ShaderNodeCombineXYZ',None,Y=.25),N('r',F+'InputColor',{'value':[.1,.4,.9,.5]}),N('m',F+'CombineTransform'),N('z',F+'InputString',{'string':said}),N('k','NodeCombineBundle',{'bundle_items':[{'name':'one','socket_type':'FLOAT'},{'name':'two','socket_type':'GEOMETRY'}]}),N('y',F+'InputBool',{'boolean':True}),N('p',G+'InputPosition'),N('d','ShaderNodeVectorMath',{'operation':'LENGTH'}),
        N('b',G+'Bake',{'bake_items':EACH}),N('v','NodeSeparateBundle',{'bundle_items':[{'name':'one','socket_type':'FLOAT'},{'name':'two','socket_type':'GEOMETRY'}]}),N('h',G+'JoinGeometry'),N('l',F+'StringLength')]
    ls=[['Group Input','Geometry','s','Geometry'],['s','Instances','u','Instances'],['t','Frame','c','X'],['c','Vector','u','Translation'],['c','Vector','q','Position'],['Group Input','Geometry','j','Geometry'],['u','Instances','j','Geometry'],['q','Points','j','Geometry'],['c','Vector','m','Translation'],['t','Frame','k','one'],['q','Points','k','two'],['p','Position','d','Vector'],
        ['j','Geometry','b','Geometry'],['d','Value','b','Field'],['c','Vector','b','Vector'],['r','Color','b','Color'],['y','Boolean','b','Yes'],['m','Transform','b','Matrix'],['z','String','b','Text'],['k','Bundle','b','Bundle'],['b','Bundle','v','Bundle'],['b','Text','l','String'],['b','Geometry','h','Geometry'],['v','two','h','Geometry']]
    at='h'
    for i,(n,o,t,d) in enumerate((('b','Field','FLOAT','POINT'),('b','Vector','FLOAT_VECTOR','POINT'),('b','Color','FLOAT_COLOR','POINT'),('b','Yes','BOOLEAN','POINT'),('b','Matrix','FLOAT4X4','POINT'),('l','Length','INT','POINT'),('v','one','FLOAT','POINT'))):
        ns.append(N('w%d'%i,G+'StoreNamedAttribute',{'data_type':t,'domain':d},Name='got%d'%i)); ls+=[[at,'Geometry','w%d'%i,'Geometry'],[n,o,'w%d'%i,'Value']]; at='w%d'%i
    return dict({'interface':{'in':GEO,'out':GEO},'nodes':ns,'links':ls+[[at,'Geometry','Group Output','Geometry']],'geometry':WEIGHTY,'frames':[1,2],'read':[1,1.5,2],'node':'b'},**k)
check('bake one of everything',one_bake+'single',[with_each(bakes={'b':LONG})],FT,BAKED)
if sys.argv[1:]==['bake']: print(json.dumps(with_each(bakes={'b':dict(LONG,bake_target='DISK',use_custom_path=True,directory=os.path.abspath(HERE+'files/bake'))},feature=one_bake+'single'))); sys.exit()
theirs=['./files/bake/%s/%s'%(d,f) for d in ('meta','blobs') for f in sorted(os.listdir(HERE+'files/bake/'+d))]
check('read a bake of Blender',one_bake+'pack_single',[with_each(bake_files=theirs,bakes={'b':{'use_custom_path':True,'directory':'files:'}})],FT,BAKED)

def dump(checks):
    parts=[]
    for c in checks:
        cs=c['cases']; head={k:v for k,v in c.items() if k!='cases'}
        parts.append('  {'+json.dumps(head)[1:-1]+', "cases": [\n'+',\n'.join('   '+json.dumps(x,separators=(',',':')) for x in cs)+'\n  ]}')
    return '{\n "port": {"entry": "geonodes_check.main"},\n "checks": [\n'+',\n'.join(parts)+'\n ]\n}\n'
open(HERE+'parity.json','w').write(dump(C))
