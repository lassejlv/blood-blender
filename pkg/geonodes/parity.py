# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes parity.json and shapes/ of this package: the checks are too many to keep by hand.

    python3 pkg/geonodes/parity.py     from the root of the repository
"""
import json,random
R=random.Random(5)
P='pkg/geonodes/parity.json'
r=lambda a,b:round(R.uniform(a,b),4)
def floats(n,a=-3,b=3): return [r(a,b) for _ in range(n)]
def ints(n,a=-100,b=100): return [R.randint(a,b) for _ in range(n)]
def vecs(n,a=-3,b=3,k=3): return [[r(a,b) for _ in range(k)] for _ in range(n)]
def quats(n): return [[round(R.gauss(0,1),4) for _ in range(4)] for _ in range(n)]
def unit(v): l=sum(x*x for x in v)**.5; return [x/l for x in v]
def mats(n,affine=False):
    out=[]
    for _ in range(n):
        m=[r(-2,2) for _ in range(16)]
        if affine: m[12:]=[0,0,0,1]
        out.append(m)
    return out
AX=[[1,0,0],[0,1,0],[0,0,1],[-1,0,0],[0,-1,0],[0,0,-1],[0,0,0],[1,1,0]]
C=[]
def check(name,feature,cases,tol=(0,0),driver='node',**k):
    c={'name':name,'driver':driver,'feature':'node.'+feature,'tolerance':{'abs':tol[0],'rel':tol[1]}}
    c.update({a:b for a,b in k.items() if b is not None}); at=[x.get('inputs',{}).get('At') for x in cases]
    if len(cases)>1 and at[0] and all(a==at[0] for a in at):
        c['case']={'inputs':{'At':at[0]}}; cases=[dict(x,inputs={k:v for k,v in x['inputs'].items() if k!='At'}) for x in cases]
    c['cases']=cases; C.append(c)
def tree(nodes,links,out,ins=()): return {'interface':{'in':list(ins),'out':out},'nodes':nodes,'links':links}
F='FunctionNode'; T=(1e-6,2e-6); TREE='./../geonodes_check/oracle.py:tree'
q=quats(24)+[[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1],[-1,0,0,0],[.7071,.7071,0,0]]
v30=vecs(22)+AX
check('align rotation to vector',F+'AlignRotationToVector',[{'inputs':{'Rotation':q,'Vector':v30,'Factor':[1.0]*15+floats(15,0,1)}}],(2e-6,2e-6),sweep=['axis','pivot_axis'])
check('axes to rotation',F+'AxesToRotation',[{'inputs':{'Primary Axis':v30,'Secondary Axis':vecs(20)+AX[::-1]+[[0,0,0],[2,2,0]]}}],T,sweep=['primary_axis','secondary_axis'])
check('axis angle to rotation',F+'AxisAngleToRotation',[{'inputs':{'Axis':v30,'Angle':floats(30,-7,7)}}],T)
check('euler to rotation',F+'EulerToRotation',[{'inputs':{'Euler':vecs(30,-7,7)}}],T)
check('rotation value',F+'InputRotation',[{'props':{'rotation_euler':[.3,-1.2,2.5]}}],T)
check('invert rotation',F+'InvertRotation',[{'inputs':{'Rotation':q}}],T)
check('quaternion to rotation',F+'QuaternionToRotation',[{'inputs':dict(zip('WXYZ',map(list,zip(*(q+[[0,0,0,0]])))))}],T)
check('rotate rotation',F+'RotateRotation',[{'inputs':{'Rotation':q,'Rotate By':quats(30)}}],T,sweep=['rotation_space'])
check('rotate vector',F+'RotateVector',[{'inputs':{'Vector':v30,'Rotation':q}}],T)
check('rotation to axis angle',F+'RotationToAxisAngle',[{'inputs':{'Rotation':q}}],T)
check('rotation to euler',F+'RotationToEuler',[{'inputs':{'Rotation':quats(40)}}],(2e-6,2e-6))
check('rotation to quaternion',F+'RotationToQuaternion',[{'inputs':{'Rotation':q}}],T)
cr=['Column %d Row %d'%(a,b) for a in range(1,5) for b in range(1,5)]
check('combine matrix',F+'CombineMatrix',[{'inputs':{n:floats(6) for n in cr}},{}])
check('separate matrix',F+'SeparateMatrix',[{'inputs':{'Matrix':mats(8)}}])
check('combine transform',F+'CombineTransform',[{'inputs':{'Translation':v30,'Rotation':q,'Scale':vecs(30)}}],T)
def trs(n):
    out=[]
    for _ in range(n):
        w,x,y,z=unit([R.gauss(0,1) for _ in range(4)]); s=[r(.2,3)*R.choice([1,1,-1]) for _ in range(3)]
        m=[[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]
        out.append(sum([[round(m[i][j]*s[j],5) for j in range(3)]+[r(-3,3)] for i in range(3)],[])+[0,0,0,1])
    return out
check('separate transform',F+'SeparateTransform',[{'inputs':{'Transform':trs(20)}},{'inputs':{'Transform':mats(6,True)}}],(2e-6,2e-6))
sing=[[1,2,3,4,2,4,6,8,0,0,1,0,0,0,0,1],[0]*16,[1,0,0,0,0,1,0,0,0,0,0,0,0,0,0,1]]
check('invert matrix',F+'InvertMatrix',[{'inputs':{'Matrix':trs(10)+sing}}],(2e-6,5e-6))
check('determinant',F+'MatrixDeterminant',[{'inputs':{'Matrix':trs(10)+mats(10)+sing}}],(1e-5,1e-5))
check('multiply matrices',F+'MatrixMultiply',[{'inputs':{'Matrix':mats(12),'Matrix_001':mats(12)}}],T)
check('singular values',F+'MatrixSVD',[{'inputs':{'Matrix':trs(8)+mats(12)+[[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1],[0]*16,[0,2,0,0,0,0,3,0,1,0,0,0,0,0,0,1],sing[0]]}}],(3e-6,3e-6))
check('project point',F+'ProjectPoint',[{'inputs':{'Vector':v30,'Transform':mats(28)+sing[:2]}}],(5e-6,1e-5))
check('transform direction',F+'TransformDirection',[{'inputs':{'Direction':v30,'Transform':mats(30)}}],T)
check('transform point',F+'TransformPoint',[{'inputs':{'Vector':v30,'Transform':mats(30)}}],T)
check('transpose matrix',F+'TransposeMatrix',[{'inputs':{'Matrix':mats(6)}}])
big=[2147483647,-2147483648,0,1,-1,5,-5,2]
check('bit math',F+'BitMath',[{'inputs':{'A':ints(20,-2**31,2**31-1)+big,'B':ints(20,-2**31,2**31-1)+big[::-1],'Shift':list(range(-10,10))+[32,-32,40,-40,31,-31,0,1]}}],sweep=['operation'])
check('boolean math',F+'BooleanMath',[{'props':{'operation':o},'inputs':dict({'Boolean':[False,False,True,True]},**({} if o=='NOT' else {'Boolean_001':[False,True,False,True]}))} for o in 'AND OR NOT NAND NOR XNOR XOR IMPLY NIMPLY'.split()],sweep=['tree'])
ia,ib,ic=ints(24,-60,60)+[7,-7,7,-7,0,5],ints(24,-9,9)+[3,3,-3,-3,4,0],ints(30,-9,9)
check('integer math',F+'IntegerMath',[{'inputs':{'Value':ia,'Value_001':ib,'Value_002':ic}}],sweep=['operation','tree'])
check('large integers',F+'IntegerMath',[{'inputs':{'Value':big+[65536,-65536,46341,12345678],'Value_001':[1,2,3,2,31,2,3,33,65536,65536,46341,100],'Value_002':[1]*12}}],sweep=['operation'])
check('float to integer',F+'FloatToInt',[{'inputs':{'Float':floats(20,-20,20)+[.5,1.5,2.5,-.5,-1.5,-2.5,0,1e9,-1e9]}}],sweep=['rounding_mode'])
u=lambda n:floats(n,0,1)
check('combine color',F+'CombineColor',[{'inputs':{'Red':u(24)+[0,1,0,1.5],'Green':u(24)+[0,1,1,.5],'Blue':u(24)+[0,1,.5,2],'Alpha':u(28)}}],T,sweep=['mode'])
check('separate color',F+'SeparateColor',[{'inputs':{'Color':vecs(24,0,1,4)+[[0,0,0,1],[1,1,1,0],[.5,.5,.5,1],[2,.5,.1,1],[1,0,0,1],[0,0,1,.5]]}}],T,sweep=['mode'])
check('color value',F+'InputColor',[{'props':{'value':[.1,.6,.3,.8]}}])
0 and check('integer vector value',F+'InputIntVector',[tree([{'name':'v','type':F+'InputIntVector','props':{'vector':[4,-7,12]}}],[['v','Vector','Group Output','V']],[['V','NodeSocketVector']])],driver=TREE)
check('boolean value',F+'InputBool',[{'props':{'boolean':True}},{'props':{'boolean':False}}],sweep=['tree'])
check('integer value',F+'InputInt',[{'props':{'integer':-42}}],sweep=['tree'])
check('vector value',F+'InputVector',[{'props':{'vector':[.25,-1.5,3]}}],sweep=['tree'])
check('vector component',F+'GetVectorComponent',[{'inputs':{'Vector':vecs(8),'Index':[0,1,2,0,1,2,3,-1]}}],sweep=['tree'])
ids=ints(30,-2**31,2**31-1)+[0,1,2,3]
check('random value',F+'RandomValue',[{'props':{'data_type':'FLOAT'},'inputs':{'Min':floats(34),'Max':floats(34,3,9),'ID':ids,'Seed':ids[::-1]}},
 {'props':{'data_type':'INT'},'inputs':{'Min':ints(34),'Max':ints(34),'ID':ids,'Seed':ids[::-1]}},
 {'props':{'data_type':'INT'},'inputs':{'Min':-2**31,'Max':2**31-1,'ID':ids}},
 {'props':{'data_type':'BOOLEAN'},'inputs':{'Probability':u(34),'ID':ids,'Seed':ids[::-1]}},
 {'props':{'data_type':'FLOAT_VECTOR'},'inputs':{'Min':vecs(34),'Max':vecs(34,3,9),'ID':ids,'Seed':ids[::-1]}}],T)
check('random value of the index',F+'RandomValue',[{'inputs':{'Seed':[7]*12}}],T)
h=lambda t,v:{'props':{'data_type':t},'inputs':{'Value':v,'Seed':ints(len(v),-5,99) if isinstance(v,list) else 3}}
check('hash value',F+'HashValue',[h('FLOAT',floats(20)+[0,-0.0,1]),h('INT',ids),h('VECTOR',vecs(20)),h('RGBA',vecs(12,0,1,4)),h('ROTATION',[[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]]),h('MATRIX',mats(8)),h('STRING',''),h('STRING','Suzanne'),h('STRING','bl\u00f8d \u65e5\u672c')])
fa,fb=floats(16)+[1,1,1,2],floats(16)+[1,1.001,1.0005,-2]
cv=vecs(16)+[[1,2,3],[1,2,3],[0,0,0],[1,0,0]]; cw=vecs(16)+[[1,2,3],[3,2,1],[0,0,0],[1,0.0005,0]]
OPS=['LESS_THAN','LESS_EQUAL','GREATER_THAN','GREATER_EQUAL','EQUAL','NOT_EQUAL']
def cmp(t,a,b,ops=OPS,**k): return [{'props':dict(data_type=t,operation=o,**k),'inputs':{'A':a,'B':b}} for o in ops]
cases=cmp('FLOAT',fa,fb)+cmp('INT',ia,ib)
for m in ['ELEMENT','LENGTH','AVERAGE','DOT_PRODUCT','DIRECTION']:
    for c in cmp('VECTOR',cv,cw,mode=m):
        if m=='DOT_PRODUCT': c['inputs']['C']=floats(20)
        if m=='DIRECTION': c['inputs']['Angle']=floats(20,0,3)
        cases.append(c)
cases+=cmp('RGBA',vecs(12,0,1,4)+[[.1,.2,.3,1]],vecs(12,0,1,4)+[[.1,.2,.3,0]],['EQUAL','NOT_EQUAL','BRIGHTER','DARKER'])
cases+=cmp('STRING','abc','abc',OPS[4:])+cmp('STRING','abc','abd',OPS[4:])
check('compare',F+'Compare',cases)
cases=[]
for t in ['OBJECT','COLLECTION','MATERIAL','IMAGE','FONT','SOUND']:
    for o in OPS[4:]:
        for b in 'ab': cases.append(tree([{'name':'c','type':F+'Compare','props':{'data_type':t,'operation':o},'inputs':{'A':{'data':t,'name':'a'},'B':{'data':t,'name':b}}}],[['c','Result','Group Output','R']],[['R','NodeSocketBool']]))
        cases[-1]['props']=cases[-2]['props']={'data_type':t,'operation':o}
0 and check('compare data-blocks',F+'Compare',cases,driver=TREE)
# text
def tx(node,cases,name=None,**k): check(name or node.lower(),F+node,[{'inputs':c} for c in cases],**k)
W='  Hello, blood world  '
tx('StringLength',[{'String':s} for s in ('','abc','bl\u00f8d \u65e5\u672c')],'string length')
tx('SliceString',[{'String':W,'Position':[0,2,-3,5,30,18,3],'Length':[5,5,6,0,4,40,1]}],'slice string')
tx('ReplaceString',[{'String':W,'Find':a,'Replace':b} for a,b in (('o','00'),('l',''),('','x'),('zz','x'),('ll','l'))]+[{'String':'aaaa','Find':'aa','Replace':'a'}],'replace string')
tx('FindInString',[{'String':W,'Search':s} for s in ('o','lo','x','','  ')]+[{'String':'aaaa','Search':'aa'},{'String':'bl\u00f8d bl\u00f8d','Search':'d'},{'String':'','Search':'d'}],'find in string',sweep=['in:Mode'])
tx('MatchString',[{'String':'suzanne.001','Key':s} for s in ('suz','001','ann','x','')],'match string',sweep=['in:Operation'])
tx('ReverseString',[{'String':W},{'String':''}],'reverse string')
tx('SetStringCase',[{'String':'Hello Wor1d_z'},{'String':''}],'set string case',sweep=['in:Case'])
tx('TrimString',[dict(zip(('String','Characters','Whitespace','Start','End'),c)) for c in ((W,'',True,True,True),(W,'',True,False,True),(W,'',True,True,False),(W,'Hd',True,True,True),('xxabcxyx','xy',False,True,True),(W,'x',False,True,True),('   ','',True,True,True))],'trim string')
tx('SplitString',[{'String':'a,b,,c','Separator':s} for s in (',','',',,','x')]+[{'String':'','Separator':','}],'split string')
sv=['12.5','-0.25e2abc','abc','','1e40','1e-50','.5','5.','+3','inf','-7','1e','0x10',' 4','123456789','0.1']
iv=['42','-17x','abc','','2147483647','2147483648','-2147483648','+3',' 4','007','-']
check('string to value',F+'StringToValue',[{'props':{'data_type':'FLOAT'},'inputs':{'String':s}} for s in sv]+[{'props':{'data_type':'INT'},'inputs':{'String':s}} for s in iv]+[{'props':{'data_type':'INT'},'inputs':{'String':s,'Base':b}} for s,b in (('ff',16),('Zz',36),('1012',2),('7',99))])
check('value to string',F+'ValueToString',[{'props':{'data_type':'FLOAT'},'inputs':{'Value':[1.5,-2.25,.125,1e7,123456.789,0,-0.0,2.5,.1,-3.999],'Decimals':[0,1,2,3,4,5,1,0,12,2]}},{'props':{'data_type':'INT'},'inputs':{'Value':[0,255,-255,2147483647,-2147483648,35,7],'Base':[10,16,2,36,10,36,1],'Padding':[3,0,12,0,14,-4,3]}}])
check('string value',F+'InputString',[{'props':{'string':'Hello, blood'}}])
def hashed(node,**k):
    outs=k.pop('outs',['String']); ns=[dict(name='n',type=F+node,**k)]; ls=[]
    for i,o in enumerate(outs):
        ns.append({'name':'h%d'%i,'type':F+'HashValue','props':{'data_type':'STRING'}}); ls+=[['n',o,'h%d'%i,'Value'],['h%d'%i,'Hash','Group Output','R%d'%i]]
    return tree(ns,ls,[['R%d'%i,'NodeSocketInt'] for i in range(len(outs))])
check('special characters',F+'InputSpecialCharacters',[hashed('InputSpecialCharacters',outs=['Line Break','Tab'])],driver=TREE)
L='\u00e6\u00f8\u00e5\u00c6\u00d8\u00c5\u00df\u00ff\u0105\u017e\u017d\u03b1\u03a9\u0436\u0416\u0561\u0531\u24d0\u24b6\uff41\uff21\u01c6\u1f00\u1f08\u65e5\u0131\u0130'
# Letters that the driver cannot read back are compared by their hash.
for up in ('Uppercase','Lowercase'):
    check('case of other letters',F+'SetStringCase',[hashed('SetStringCase',inputs={'String':c,'Case':up}) for c in list(L)+[L]],driver=TREE)
check('other letters in text',F+'ReverseString',[hashed('ReverseString',inputs={'String':L})],driver=TREE)
check('trim other letters',F+'TrimString',[hashed('TrimString',inputs={'String':'\u65e5 bl\u00f8d \u65e5','Characters':'\u65e5'})],driver=TREE)
check('slice other letters',F+'SliceString',[hashed('SliceString',inputs={'String':L,'Position':2,'Length':4})],driver=TREE)
def fmtc(f,items,vals):
    return tree([{'name':'f','type':F+'FormatString','props':{'format_items':[{'name':n,'socket_type':t} for n,t in items]},'inputs':dict({'Format':f},**vals)}],[['f','String','Group Output','S']],[['S','NodeSocketString']])
FF=['{}','{:10}','{:.3}','{:g}','{:G}','{:e}','{:.2E}','{:f}','{:.0f}','{:a}','{:A}','{:.2a}','{:+08.2f}','{:*^12.1f}','{: }','{:###.##}','{:##}','{:<010}','{:012}','{:.##}']
FI=['{}','{:5}','{:<5}','{:^5}','{:*>5}','{:+}','{: }','{:05}','{:b}','{:B}','{:d}','{:o}','{:x}','{:X}','{:####}','{:##.##}','{:<05}']
FS=['{}','{:6}','{:>6}','{:^6}','{:.2}','{:?}','{:s}','{:*^8.2}','{:.0}']
cs=[fmtc('|'.join('{x'+f[1:] for f in FF[a:a+4]),[('x','FLOAT')],{'x':x}) for x in (1e7,1234567.0,16777216.0,1e6,.0001,1.5e-5,.1,123456.79,-0.0,3.0,-2.5) for a in range(0,20,4)]
cs+=[fmtc('|'.join('{x'+f[1:] for f in FI),[('x','INT')],{'x':x}) for x in (0,5,-42,65,255,300)]
cs+=[fmtc('|'.join('{x'+f[1:] for f in FS),[('x','STRING')],{'x':x}) for x in ('abc','','a longer one')]
abc=[('a','FLOAT'),('b','INT'),('name','STRING')]; val={'a':3.14159,'b':7,'name':'blood'}
cs+=[fmtc(f,abc,val) for f in ('{} and {} of {}','{{{b}}} {name}','{2} {1} {0}','{a:{b}.2f}|{a:.{b}f}|{name:>{b}}','no fields','{b} {b:{b}}')]
for c in cs: c['letters']=400
check('format string',F+'FormatString',cs,driver=TREE)
G='GeometryNode'; NODE='./../geonodes_check/oracle.py:node'
flat=lambda v:[x for a in v for x in a]
SUZ='fixture:suzanne'; CUBE='fixture:cube_uv'
import os
os.makedirs('pkg/geonodes/shapes',exist_ok=True)
def shape(name,g): json.dump(g,open('pkg/geonodes/shapes/%s.json'%name,'w'),separators=(',',':')); return './shapes/%s.json'%name
def pts(n,s=3): 
    return {'points':flat(vecs(n,-s,s)),'attributes':{'id':{'type':'INT','domain':'point','data':ints(n)},'radius':{'type':'FLOAT','domain':'point','data':floats(n,.1,1)}}}
def crv(sizes,extra=None):
    n=sum(sizes); off=[0]
    for k in sizes: off.append(off[-1]+k)
    return {'curves':flat(vecs(n)),'offsets':off,'attributes':dict({'cyclic':{'type':'BOOLEAN','domain':'curve','data':[i%2==1 for i in range(len(sizes))]},'radius':{'type':'FLOAT','domain':'point','data':floats(n,.1,1)}},**(extra or {}))}
def layer(name,sizes): c=crv(sizes); return {'name':name,'strokes':c['curves'],'offsets':c['offsets'],'attributes':{}}
PTS=shape('points',pts(14)); CRV=shape('curves',crv([4,5,1,3,2])); PEN=shape('pencil',{'layers':[layer('Lines',[3,4]),layer('Fills',[5]),layer('Notes',[2,2])],'attributes':{}})
INS={'instances':[CUBE,shape('three',pts(3))],'handles':[0,1,0,0,1],'matrices':trs(5)}
ALL={'join':[CUBE,shape('five',pts(5)),shape('two_curves',crv([3,2])),INS]}
GEO=[['Geometry','NodeSocketGeometry']]
KIND={'FLOAT':'NodeSocketFloat','INT':'NodeSocketInt','BOOLEAN':'NodeSocketBool','FLOAT_VECTOR':'NodeSocketVector','FLOAT_COLOR':'NodeSocketColor','QUATERNION':'NodeSocketRotation','FLOAT4X4':'NodeSocketMatrix','VECTOR':'NodeSocketVector','RGBA':'NodeSocketColor','ROTATION':'NodeSocketRotation','MATRIX':'NodeSocketMatrix','STRING':'NodeSocketString'}
ON={'POINT':SUZ,'EDGE':SUZ,'FACE':SUZ,'CORNER':CUBE,'CURVE':CRV,'INSTANCE':INS,'LAYER':PEN}
def N(name,type,props=None,**inputs): return {'name':name,'type':type,'props':props or {},'inputs':{k.replace('__',' '):v for k,v in inputs.items()}}
def noise(t,name='v',seed=0):
    """A field of the type with a different value for each element."""
    rnd=lambda nm,dt,s,**i:N(nm,F+'RandomValue',{'data_type':dt},Seed=s,**i)
    if t in('FLOAT','INT','BOOLEAN','FLOAT_VECTOR'):
        return [rnd(name,t,seed)],[],[name,'Value']
    if t=='FLOAT_COLOR': return [rnd(name,'FLOAT_VECTOR',seed)],[],[name,'Value']
    if t=='QUATERNION': return [rnd(name+'0','FLOAT_VECTOR',seed),N(name,F+'EulerToRotation')],[[name+'0','Value',name,'Euler']],[name,'Rotation']
    if t in('FLOAT4X4','TRANSFORM'):
        a,l,o=noise('QUATERNION',name+'q',seed); b=rnd(name+'l','FLOAT_VECTOR',seed+7)
        return a+[b,N(name,F+'CombineTransform')],l+[[o[0],o[1],name,'Rotation'],[name+'l','Value',name,'Translation']],[name,'Transform']
def table(case_geo,nodes,links,outs,domain,feature,props,n=48,pre=None,extra=None,oneach=None):
    """Reads fields on a domain of the geometry, element by element, with Sample Index."""
    inter=[]; ns=list(nodes); ls=list(links); src=pre or ['Group Input','Geometry']
    for i,(o,t) in enumerate(outs):
        t='FLOAT4X4' if t=='TRANSFORM' else t
        s='s%d'%i; ns.append(N(s,G+'SampleIndex',{'data_type':t,'domain':domain})); inter.append(['R%d'%i,KIND[t]])
        ls+=[[src[0],src[1],s,'Geometry'],[o[0],o[1],s,'Value'],['idx','Index',s,'Index'],[s,'Value','Group Output','R%d'%i]]
    ns.append(N('idx',G+'InputIndex'))
    c={'interface':{'in':GEO,'out':inter},'nodes':ns,'links':ls,'inputs':{'Geometry':case_geo},'props':props}
    if extra: c.update(extra)
    return c
DOM=['POINT','EDGE','FACE','CORNER','CURVE','INSTANCE','LAYER']
# The points on which the table is read: Sample Index needs something with many elements.
def grouped(feature,types,outs,tol):
    cs=[]
    for t in types:
        for d in DOM:
            for g in (0,1):
                if g and d not in('POINT','CORNER','CURVE'): continue
                a,l,o=noise(t); ns=a+[N('n',G+feature,{'data_type':t,'domain':d})]; l=l+[o+['n','Value']]
                if g: b,m,p=noise('INT','grp',3); b[0]['inputs'].update({'Min':0,'Max':2}); ns+=b; l=l+m+[p+['n','Group Index']]
                for back in ([d] if d in('INSTANCE','LAYER','EDGE') or t!=types[0] else [d,'POINT']):
                    cs.append(table(ON[d],ns,l,[(['n',x],t) for x in outs],back,feature,{'data_type':t,'domain':d}))
    check(feature,G+feature,cs,tol,driver=TREE)
def on_points(c):
    """More samples than one: the driver makes a point for each value of a field input."""
    c['interface']['in'].append(['At','NodeSocketInt']); c['inputs']=dict(c['inputs'],At=list(range(-2,46))); c['links']=[(['Group Input','At']+l[2:] if l[0]=='idx' else l) for l in c['links']]; c['nodes']=[n for n in c['nodes'] if n['name']!='idx']; return c
_table=table
def table(*a,**k):
    c=_table(*a,**k); c['interface']={'in':[list(x) for x in c['interface']['in']],'out':c['interface']['out']}; return on_points(c)
L5=(1e-5,1e-5)
check('geometry of every kind',G+'SetGeometryName',[{'inputs':{'Geometry':g,'Name':'x'}} for g in (SUZ,PTS,CRV,PEN,INS,ALL)],T,driver=NODE)
grouped('AccumulateField',['FLOAT','INT','FLOAT_VECTOR','TRANSFORM'],['Leading','Trailing','Total'],(2e-5,2e-5))
grouped('FieldAverage',['FLOAT','FLOAT_VECTOR'],['Mean','Median'],T)
grouped('FieldMinAndMax',['FLOAT','INT','FLOAT_VECTOR'],['Min','Max'],T)
grouped('FieldVariance',['FLOAT','FLOAT_VECTOR'],['Standard Deviation','Variance'],T)
AT=['FLOAT','INT','BOOLEAN','FLOAT_VECTOR','FLOAT_COLOR','QUATERNION','FLOAT4X4']
cs=[]; cd=[]; ci=[]
for i,t in enumerate(AT):
    for j,d in enumerate(DOM):
        if i and j and (i+j)%3 and t!='FLOAT_VECTOR': continue
        a,l,o=noise(t); p={'data_type':t,'domain':d}
        e,m,q=noise('INT','at',5); e[0]['inputs'].update({'Min':-1,'Max':12})
        cs.append(table(ON[d],a+e+[N('n',G+'FieldAtIndex',p)],l+m+[o+['n','Value'],q+['n','Index']],[(['n','Value'],t)],d,'',p))
        for back in sorted({d,'POINT' if d in('EDGE','FACE','CORNER','CURVE') else d,'CORNER' if d in('POINT','EDGE','FACE') else d}):
            if back in('POINT','CORNER') and d!=back and i%2 and t!='BOOLEAN': continue
            cd.append(table(ON[d],a+[N('n',G+'FieldOnDomain',p)],l+[o+['n','Value']],[(['n','Value'],t)],back,'',p))
        c=table(ON[d],a,l,[(o,t)],d,'',p); c['nodes'][-1]['props']['clamp']=bool((i+j)%2); ci.append(c)
check('evaluate at index',G+'FieldAtIndex',cs,T,driver=TREE)
check('evaluate on domain',G+'FieldOnDomain',cd,(1e-5,1e-5),driver=TREE)
check('sample index',G+'SampleIndex',ci,T,driver=TREE)
cs=[]
for t in ['FLOAT','INT','FLOAT_VECTOR','FLOAT_COLOR']:
    for d,g in (('POINT',SUZ),('EDGE',CUBE),('FACE',SUZ),('CORNER',CUBE),('POINT',CRV)):
        for it in (1,3):
            a,l,o=noise(t); w,m,p=noise('FLOAT','w',9)
            cs.append(table(g,a+w+[N('n',G+'BlurAttribute',{'data_type':t},Iterations=it)],l+m+[o+['n','Value'],p+['n','Weight']],[(['n','Value'],t)],d,'',{'data_type':t}))
check('blur attribute',G+'BlurAttribute',cs,T,driver=TREE)
def near(name,domain,n=60):
    """Places that have one nearest element, not two that share a corner or an edge."""
    m=json.load(open('tools/parity/fixtures/%s.json'%name)); P=lambda i:m['positions'][3*i:3*i+3]; mix=lambda ps:[sum(c)/len(ps) for c in zip(*ps)]
    fo,cv=m['face_offsets'],m['corner_verts']; out=[]
    for _ in range(n):
        f=R.randrange(len(fo)-1); vs=[P(v) for v in cv[fo[f]:fo[f+1]]]
        if domain=='POINT': p=vs[0]
        elif domain=='EDGE': p=mix(vs[:2])
        elif domain=='FACE': p=mix(vs[:3])
        else: p=mix([mix(vs[:3])]+vs[:1]*2)
        out.append([round(x+R.uniform(-.004,.004),5) for x in p])
    return out
check('sample nearest',G+'SampleNearest',[{'props':{'domain':d},'inputs':{'Geometry':'fixture:'+g,'Sample Position':near(g,d)}} for d in ('POINT','EDGE','FACE','CORNER') for g in ('ico_sphere' if d=='CORNER' else 'suzanne','torus')]+[{'props':{'domain':'POINT'},'inputs':{'Geometry':PTS,'Sample Position':vecs(40)}}],driver=NODE)
cs=[]
for t in ('FLOAT','FLOAT_VECTOR'):
    for d in DOM:
        a,l,o=noise(t); b,m,p=noise('BOOLEAN','sel',4)
        for s in (0,1):
            cs.append({'interface':{'in':GEO,'out':[[x,KIND[t]] for x in ('Mean','Median','Sum','Min','Max','Range','Standard Deviation','Variance')]},'nodes':a+b+[N('n',G+'AttributeStatistic',{'data_type':t,'domain':d})],
              'links':l+m+[['Group Input','Geometry','n','Geometry'],o+['n','Attribute']]+([p+['n','Selection']] if s else [])+[['n',x,'Group Output',x] for x in ('Mean','Median','Sum','Min','Max','Range','Standard Deviation','Variance')],'inputs':{'Geometry':ON[d]},'props':{'data_type':t,'domain':d}})
check('attribute statistic',G+'AttributeStatistic',cs,(2e-6,2e-6),driver=TREE)
check('domain size',G+'AttributeDomainSize',[{'props':{'component':c},'inputs':{'Geometry':g}} for c,g in (('MESH',SUZ),('POINTCLOUD',PTS),('CURVE',CRV),('INSTANCES',INS),('GREASEPENCIL',PEN),('MESH',ALL),('INSTANCES',ALL),('CURVE',CUBE))],driver=NODE)
def through(node,geo,out='Geometry',**k): return {'inputs':dict({'Geometry':geo},**k)}
# Store, then read back both ways: as the geometry and through the name.
def store(t,d,geo,name='made',sel=False,back=None):
    a,l,o=noise('FLOAT' if t=='INT8' else 'FLOAT_VECTOR' if t in('FLOAT2','FLOAT4') else 'FLOAT_COLOR' if t=='BYTE_COLOR' else t); ns=a+[N('n',G+'StoreNamedAttribute',{'data_type':t,'domain':d},Name=name)]
    ls=l+[['Group Input','Geometry','n','Geometry'],o+['n','Value'],['n','Geometry','Group Output','Geometry']]
    if sel: b,m,p=noise('BOOLEAN','sel',4); ns+=b; ls+=m+[p+['n','Selection']]
    u={'FLOAT2':'FLOAT_VECTOR','FLOAT4':'FLOAT_VECTOR','INT8':'INT','BYTE_COLOR':'FLOAT_COLOR'}.get(t,t)
    ns+=[N('r',G+'InputNamedAttribute',{'data_type':u},Name=name),N('s',G+'SampleIndex',{'data_type':u,'domain':d}),N('x',G+'SampleIndex',{'data_type':'BOOLEAN','domain':d})]
    ls+=[['n','Geometry','s','Geometry'],['r','Attribute','s','Value'],['Group Input','At','s','Index'],['s','Value','Group Output','R'],['n','Geometry','x','Geometry'],['r','Exists','x','Value'],['Group Input','At','x','Index'],['x','Value','Group Output','E']]
    return {'interface':{'in':GEO+[['At','NodeSocketInt']],'out':GEO+[['R',KIND[u]],['E','NodeSocketBool']]},'nodes':ns,'links':ls,'inputs':{'Geometry':geo,'At':list(range(48))},'props':{'data_type':t,'domain':d}}
ST=AT+['INT8','FLOAT2','FLOAT4','BYTE_COLOR']
cs=[store(t,d,ON[d],sel=(i+j)%2==1) for i,t in enumerate(ST) for j,d in enumerate(DOM) if t in('FLOAT','FLOAT_VECTOR') or (i+j)%3==0]
cs+=[store('FLOAT_VECTOR','POINT',g,'position',True) for g in (SUZ,PTS,CRV)]+[store('FLOAT_VECTOR','INSTANCE',INS,'position',True),store('INT','POINT',SUZ,'id'),store('FLOAT','POINT',PTS,'radius',True),store('FLOAT','POINT',INS)]
check('store named attribute',G+'StoreNamedAttribute',cs,L5,driver=TREE)
cs=[]
for t in AT:
    c=store(t,'POINT',PTS); c['props']={'data_type':t}; cs.append(c)
check('named attribute',G+'InputNamedAttribute',cs,L5,driver=TREE)
def capture(d,geo,types=('FLOAT','FLOAT_VECTOR'),sel=False):
    """Moves the geometry after the capture, so that the values must be the ones from before."""
    ns=[N('n',G+'CaptureAttribute',{'domain':d,'capture_items':[{'name':'v%d'%i,'socket_type':t} for i,t in enumerate(types)]}),N('mv',G+'SetPosition',Offset=[1,2,3])]; ls=[['Group Input','Geometry','n','Geometry'],['n','Geometry','mv','Geometry']]; out=[]
    for i,t in enumerate(types):
        a,l,o=noise({'VECTOR':'FLOAT_VECTOR','RGBA':'FLOAT_COLOR'}.get(t,t),'v%d'%i,i) if t!='VECTOR' else ([N('v%d'%i,G+'InputPosition')],[],['v%d'%i,'Position'])
        ns+=a; ls+=l+[o+['n','v%d'%i]]; k={'VECTOR':'FLOAT_VECTOR','RGBA':'FLOAT_COLOR'}.get(t,t)
        ns.append(N('s%d'%i,G+'SampleIndex',{'data_type':k,'domain':d})); ls+=[['mv','Geometry','s%d'%i,'Geometry'],['n','v%d'%i,'s%d'%i,'Value'],['Group Input','At','s%d'%i,'Index'],['s%d'%i,'Value','Group Output','R%d'%i]]; out.append(['R%d'%i,KIND[k]])
    if sel: b,m,p=noise('BOOLEAN','sel',4); ns+=b; ls+=m+[p+['n','Selection']]
    return {'interface':{'in':GEO+[['At','NodeSocketInt']],'out':out},'nodes':ns,'links':ls,'inputs':{'Geometry':geo,'At':list(range(48))},'props':{'domain':d}}
check('capture attribute',G+'CaptureAttribute',[capture(d,ON[d],('FLOAT','VECTOR'),i%2==1) for i,d in enumerate(DOM)]+[capture('POINT',SUZ,('INT','BOOLEAN','RGBA'))],T,driver=TREE)
check('id',G+'InputID',[table(g,[N('n',G+'InputID')],[],[(['n','ID'],'INT')],d,'',{}) for g,d in ((PTS,'POINT'),(SUZ,'POINT'),(SUZ,'FACE'))],driver=TREE)
check('radius',G+'InputRadius',[table(g,[N('n',G+'InputRadius')],[],[(['n','Radius'],'FLOAT')],'POINT','',{}) for g in (PTS,CRV)],T,driver=TREE)
check('layer selection',G+'InputNamedLayerSelection',[table(PEN,[N('n',G+'InputNamedLayerSelection',Name=x)],[],[(['n','Selection'],'BOOLEAN')],'LAYER','',{}) for x in ('Fills','Notes','x')],driver=TREE)
def geo_node(node,geo,props=None,extra_nodes=(),extra_links=(),**i): return {'interface':{'in':GEO,'out':GEO},'nodes':[N('n',G+node,props,**i)]+list(extra_nodes),'links':[['Group Input','Geometry','n','Geometry'],['n','Geometry','Group Output','Geometry']]+list(extra_links),'inputs':{'Geometry':geo},'props':props or {}}
a,l,o=noise('INT'); b,m,p=noise('BOOLEAN','sel',4)
check('set id',G+'SetID',[geo_node('SetID',g,None,a+b,l+m+[o+['n','ID'],p+['n','Selection']]) for g in (SUZ,PTS,CRV,ALL)],T,driver=TREE)
MANY=shape('named',crv([3,4],{k:{'type':'FLOAT','domain':'point','data':floats(7)} for k in ('weight_a','weight_b','other')}))
check('remove attribute',G+'RemoveAttribute',[{'inputs':{'Geometry':g,'Name':n,'Pattern Mode':m}} for g in (MANY,) for m,n in (('Exact','weight_a'),('Wildcard','weight_*'),('Wildcard','*_b'),('Wildcard','other'))]+[{'inputs':{'Geometry':PTS,'Name':'radius'}},{'inputs':{'Geometry':ALL,'Name':'id'}}],T,driver=NODE)
check('rename attribute',G+'RenameAttribute',[{'inputs':{'Geometry':MANY,'Mode':m,'Old':a,'New':b,'Overwrite':w}} for m,a,b,w in (('Single','weight_a','new',False),('Single','weight_a','other',True),('Prefix','weight_','w.',False),('Prefix','weight_','x',True))]+[{'inputs':{'Geometry':PTS,'Old':'radius','New':'r'}}],T,driver=NODE)
TY=['Float','Integer','Boolean','Vector','Color','Quaternion','4x4 Matrix','String','8-Bit Integer','2D 16-Bit Integer Vector','2D Integer Vector','2D Vector','4D Vector','Byte Color']
DO=['Point','Edge','Face','Face Corner','Spline','Instance','Layer']
RICH=shape('types',crv([3,4],{'%s%d'%(t.lower(),k):{'type':t,'domain':d,'data':([1]*(7 if d=='point' else 2)*{'FLOAT_VECTOR':3,'FLOAT_COLOR':4,'QUATERNION':4,'FLOAT4X4':16}.get(t,1))} for k,(t,d) in enumerate([('INT','point'),('FLOAT','curve'),('FLOAT_VECTOR','point'),('FLOAT_COLOR','point'),('QUATERNION','curve'),('FLOAT4X4','point')])}))
base={'Geometry':RICH}
check('attribute names',G+'GetAttributeNames',[{'inputs':{'Geometry':g}} for g in (RICH,CUBE,PTS,ALL)]+[{'inputs':dict(base,**{'Filter Data Type':True,'Data Type':t})} for t in TY]+[{'inputs':{'Geometry':g,'Filter Domain':True,'Domain':d}} for d in DO for g in (RICH,CUBE)],driver=NODE)
check('join geometry',G+'JoinGeometry',[{'interface':{'in':[['A','NodeSocketGeometry'],['B','NodeSocketGeometry'],['C','NodeSocketGeometry']],'out':GEO},'nodes':[N('n',G+'JoinGeometry')],'links':[['Group Input',x,'n','Geometry'] for x in 'ABC']+[['n','Geometry','Group Output','Geometry']],'inputs':dict(zip('ABC',g))} for g in ((SUZ,CUBE,PTS),(PTS,pts(4),{'points':flat(vecs(3)),'attributes':{}}),(CRV,MANY,crv([2])),(PEN,{'layers':[layer('Fills',[4]),layer('New',[2])],'attributes':{}},CUBE),(INS,ALL,CUBE))],T,driver=TREE)
check('separate components',G+'SeparateComponents',[{'inputs':{'Geometry':g}} for g in (ALL,PEN)],T,driver=NODE)
check('geometry component',G+'GetGeometryComponent',[{'inputs':{'Geometry':g,'Type':t,'Remove':r}} for t,g in (('Mesh',ALL),('Point Cloud',ALL),('Curve',ALL),('Instances',ALL),('Grease Pencil',PEN),('Volume',ALL)) for r in (True,False)],T,driver=NODE)
check('join strings',G+'StringJoin',[{'interface':{'in':[],'out':[['S','NodeSocketString']]},'nodes':[N('a',F+'InputString',{'string':'one'}),N('b',F+'InputString',{'string':'two'}),N('c',F+'InputString',{'string':''}),N('n',G+'StringJoin',Delimiter=d)],'links':[[x,'String','n','Strings'] for x in 'abc'[:k]]+[['n','String','Group Output','S']]} for d,k in ((', ',3),('',2),('-',1))],driver=TREE)
check('scene time',G+'InputSceneTime',[{'frame':f} for f in (1,37)],T,sweep=['tree'],driver=NODE)
check('is viewport',G+'IsViewport',[{}])
check('warning',G+'Warning',[{'props':{'warning_type':t},'inputs':{'Show':s,'Message':'careful'}} for t in ('ERROR','WARNING','INFO') for s in (False,True) if not(t=='ERROR' and s)])
sel,sl,so=noise('BOOLEAN','sel',4)
def select(node,geo,props): return geo_node(node,geo,props,sel,sl+[so+['n','Selection']])
PEN2=shape('strokes',{'layers':[layer('A',[3]*9),layer('B',[2,4]*5)],'attributes':{}})
SEP={'POINT':(SUZ,PTS,CRV,PEN2,ALL),'EDGE':(SUZ,),'FACE':(SUZ,CUBE),'CURVE':(CRV,PEN2),'INSTANCE':(INS,),'LAYER':(PEN,)}
check('delete geometry',G+'DeleteGeometry',[select('DeleteGeometry',g,{'domain':d,'mode':m}) for d,gs in SEP.items() for g in gs for m in (('ALL','EDGE_FACE','ONLY_FACE') if g in(SUZ,CUBE) else ('ALL',))]+[geo_node('DeleteGeometry',SUZ,{'domain':'POINT','mode':'ALL'})],T,driver=TREE)
def both(c):
    c['interface']['out']=[['S','NodeSocketGeometry'],['I','NodeSocketGeometry']]; c['links']=[l for l in c['links'] if l[2]!='Group Output']+[['n','Selection','Group Output','S'],['n','Inverted','Group Output','I']]; return c
check('separate geometry',G+'SeparateGeometry',[both(select('SeparateGeometry',g,{'domain':d})) for d,gs in SEP.items() for g in gs],T,driver=TREE)
w,wl,wo=noise('FLOAT','w',8); gr,gl,go=noise('INT','grp',3); gr[0]['inputs'].update({'Min':-2,'Max':2})
check('sort elements',G+'SortElements',[geo_node('SortElements',g,{'domain':d},sel+w+gr,(sl+[so+['n','Selection']] if k&1 else [])+[wo+['n','Sort Weight']]+([go+['n','Group ID']] if k&2 else [])) for d,gs in {'POINT':(CUBE,PTS),'EDGE':(CUBE,),'FACE':(CUBE,),'CURVE':(CRV,),'INSTANCE':(INS,)}.items() for g in gs for k in range(4)],T,driver=TREE)
check('transform geometry',G+'Transform',[{'inputs':{'Geometry':ALL,'Mode':'Components','Translation':[1,2,-3],'Rotation':[.3,-.2,1.1],'Scale':[1,2,-.5]}},{'inputs':{'Geometry':ALL,'Mode':'Components','Translation':[1,2,-3]}},{'inputs':{'Geometry':ALL,'Mode':'Matrix','Transform':{'node':F+'CombineTransform','inputs':{'Translation':[1,2,3],'Rotation':[.5,.6,.7],'Scale':[1,-2,.3]}}}},{'inputs':{'Geometry':ALL,'Mode':'Matrix','Transform':mats(1,True)[0]}}],T,driver=NODE)
VAL={'FLOAT':(1.5,-2.0),'INT':(3,-7),'BOOLEAN':(False,True),'VECTOR':([1,2,3],[-1,0,.5]),'RGBA':([.1,.2,.3,1],[.9,.8,.7,.5]),'ROTATION':([.1,.2,.3],[1,0,-1]),'STRING':('no','yes')}
def out_tree(ns,ls,outs): return {'interface':{'in':[],'out':outs},'nodes':ns,'links':ls}
def value_of(t,k):
    """A node that gives a value of a kind that has no field of its own on a socket."""
    if t=='MATRIX': return [N('m%d'%k,F+'CombineTransform',Translation=[k,2,3],Scale=[1,2,1+k])],['m%d'%k,'Transform']
    if t=='GEOMETRY': return [N('m%d'%k,G+'MeshCube' if k else G+'MeshGrid')],['m%d'%k,'Mesh']
def pair(node,ids,t,by,n_props,n=None):
    ns=[N('n',node,dict(n_props))]; ls=[]
    if t in VAL:
        for k,i in enumerate(ids): ns[0]['inputs'][i]=VAL[t][k%2]
    else:
        for k,i in enumerate(ids): a,o=value_of(t,k); ns+=a; ls.append(o+['n',i])
    ns[0]['inputs'].update(by); return ns,ls
FK={'FLOAT':'NodeSocketFloat','GEOMETRY':'NodeSocketGeometry',**KIND}
VK=['FLOAT','INT','BOOLEAN','VECTOR','RGBA','ROTATION','MATRIX','STRING']
cs=[]; ci=[]; cm=[]; ce=[]
b,m,p=noise('BOOLEAN','on',4); ib,im,ip=noise('INT','ix',4); ib[0]['inputs'].update({'Min':-1,'Max':3})
for t in VK:
    for on in (False,True):
        ns,ls=pair(G+'Switch',['False','True'],t,{'Switch':on},{'input_type':t}); cs.append(dict(out_tree(ns,ls+[['n','Output','Group Output','O']],[['O',FK[t]]]),props={'input_type':t}))
        ns,ls=pair('NodeEnableOutput',['Value'],t,{'Enable':on},{'data_type':t}); ce.append(dict(out_tree(ns,ls+[['n','Value','Group Output','O']],[['O',FK[t]]]),props={'data_type':t}))
    for ix in (0,2,-1,5):
        ns,ls=pair(G+'IndexSwitch',['0','1','2'],t,{'Index':ix},{'data_type':t,'index_switch_items':[{},{},{}]}); ci.append(dict(out_tree(ns,ls+[['n','Output','Group Output','O']],[['O',FK[t]]]),props={'data_type':t}))
    for mn in 'AB':
        ns,ls=pair(G+'MenuSwitch',['A','B'],t,{'Menu':mn},{'data_type':t}); cm.append(dict(out_tree(ns,ls+[['n','Output','Group Output','O'],['n','A','Group Output','A'],['n','B','Group Output','B']],[['O',FK[t]],['A','NodeSocketBool'],['B','NodeSocketBool']]),props={'data_type':t},inputs={}))
    if t!='STRING':
        k={'VECTOR':'FLOAT_VECTOR','RGBA':'FLOAT_COLOR','ROTATION':'QUATERNION','MATRIX':'FLOAT4X4'}.get(t,t)
        ns,ls=pair(G+'Switch',['False','True'],t,{},{'input_type':t}); cs.append(table(CUBE,ns+b,ls+m+[p+['n','Switch']],[(['n','Output'],k)],'POINT','',{'input_type':t}))
        ns,ls=pair(G+'IndexSwitch',['0','1','2'],t,{},{'data_type':t,'index_switch_items':[{},{},{}]}); ci.append(table(CUBE,ns+ib,ls+im+[ip+['n','Index']],[(['n','Output'],k)],'POINT','',{'data_type':t}))
check('switch',G+'Switch',cs,T,driver=TREE)
check('index switch',G+'IndexSwitch',ci,T,driver=TREE)
check('menu switch',G+'MenuSwitch',cm,T,driver=TREE)
check('menu of items',G+'MenuSwitch',[{'props':{'data_type':'FLOAT'},'inputs':{'Menu':m,'A':1.5,'B':-2.5}} for m in 'AB'],driver=NODE)
check('enable output',G[:0]+'NodeEnableOutput',ce,T,driver=TREE)
def conv(a,b): 
    ns,ls=pair('NodeImplicitConversion',['Value'],'FLOAT',{}, {'data_type':b}); n,l,o=noise({'VECTOR':'FLOAT_VECTOR','RGBA':'FLOAT_COLOR','ROTATION':'QUATERNION','MATRIX':'FLOAT4X4'}.get(a,a),'v'); ns[0]['inputs']={}
    k={'VECTOR':'FLOAT_VECTOR','RGBA':'FLOAT_COLOR','ROTATION':'QUATERNION','MATRIX':'FLOAT4X4'}.get(b,b)
    return table(CUBE,ns+n,l+[o+['n','Value']],[(['n','Value'],k)],'POINT','',{'data_type':b})
OKC={'FLOAT':['INT','BOOLEAN','VECTOR','RGBA'],'INT':['FLOAT','BOOLEAN','VECTOR','RGBA'],'BOOLEAN':['FLOAT','INT','VECTOR','RGBA'],'VECTOR':['FLOAT','INT','BOOLEAN','RGBA','ROTATION'],'RGBA':['FLOAT','INT','BOOLEAN','VECTOR'],'ROTATION':['VECTOR','MATRIX'],'MATRIX':['ROTATION']}
check('implicit conversion','NodeImplicitConversion',[conv(a,b) for a in OKC for b in OKC[a]],T,driver=TREE)

old=json.load(open(P)); mine={c['name'] for c in C}
FIRST=[c for c in old['checks'] if c['name'] in ('set position','fields on their own','node group')]
def dump(checks):
    out='{\n "port": '+json.dumps(old['port'])+',\n "checks": [\n'
    parts=[]
    for c in checks:
        cs=c.get('cases'); head={k:v for k,v in c.items() if k!='cases'}
        s='  {'+json.dumps(head,ensure_ascii=False)[1:-1]
        if cs is not None: s+=', "cases": [\n'+',\n'.join('   '+json.dumps(x,ensure_ascii=False,separators=(',',':')) for x in cs)+'\n  ]'
        parts.append(s+'}')
    return out+',\n'.join(parts)+'\n ]\n}\n'
open(P,'w').write(dump(FIRST+C))
